"""Verknüpfte Listen: eine To-do-Liste aus Home Assistant (zum Beispiel eine Alexa-Liste) mit dem Planer abgleichen.

Die Verknüpfungen stehen in allgemein["verknuepfungen"]. Jede hat eine Art:

- "spiegeln": Einträge der Liste werden Planer-Aufgaben. Abhaken, Umbenennen und Löschen wirkt in
  beide Richtungen. Aufgaben, die im Planer angelegt werden, gehen nicht in die Liste.
- "beide": wie "spiegeln", zusätzlich landen neue Planer-Aufgaben der Person (ab dem Anlegen der
  Verknüpfung, optional nur aus einem Bereich) auch in der Liste.
- "eingang": Einträge der Liste werden Planer-Aufgaben und danach aus der Liste gelöscht.

Eine gespiegelte Aufgabe trägt a["verknuepft"] = {"v": Verknüpfungs-ID, "liste", "uid", "text", "erledigt"}.
"text" und "erledigt" sind der zuletzt abgeglichene Stand. Wer davon abweicht, hat sich geändert:
zuerst gewinnt die Liste, dann der Planer.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import timedelta
from typing import Any

from homeassistant.core import Context, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later, async_track_state_change_event, async_track_time_interval

from . import einkauf
from .daten import Planer

_LOGGER = logging.getLogger(__name__)

ARTEN = ("spiegeln", "beide", "eingang")
INTERVALL = timedelta(minutes=2)
SPERRE_S = 90  # so lange nach dem Senden an die Liste keine Änderung aus der Liste übernehmen (veraltete Daten)
MAX_LOESCHEN = 5  # mehr Löschungen auf einmal sind verdächtig (Sicherung wiederhergestellt, Liste nicht geladen)


class Verknuepfungen:
    def __init__(self, hass: HomeAssistant, planer: Planer) -> None:
        self.hass = hass
        self.planer = planer
        self._lock = asyncio.Lock()
        self._enden: list = []
        self._spaeter = None
        self._bekannt: dict[str, set[str]] = {}  # Verknüpfung → UIDs, die beim letzten Abgleich verknüpft waren
        self._ignoriert: set[str] = set()  # im Planer gelöschte UIDs, die nicht wiederkommen sollen
        self._gesendet: dict[str, float] = {}  # UID → Zeitpunkt der letzten Änderung, die wir an die Liste geschickt haben
        self._ctx = Context()

    @property
    def aktive(self) -> list[dict[str, Any]]:
        return [v for v in self.planer.allgemein.get("verknuepfungen") or [] if v.get("aktiv", True)]

    @callback
    def neu_laden(self) -> None:
        self.stoppen()
        listen = sorted({v["liste"] for v in self.aktive})
        if not listen:
            return
        self._enden.append(async_track_state_change_event(self.hass, listen, self._liste_geaendert))
        self._enden.append(async_track_time_interval(self.hass, self._takt, INTERVALL))
        self._enden.append(self.planer.zuhoeren(self._planer_geaendert))
        self._planen(2)

    @callback
    def stoppen(self) -> None:
        for e in self._enden:
            e()
        self._enden = []
        if self._spaeter:
            self._spaeter()
            self._spaeter = None

    @callback
    def _liste_geaendert(self, event: Event[EventStateChangedData]) -> None:
        self._planen(1)

    @callback
    def _takt(self, _jetzt: Any) -> None:
        self._planen(0)

    @callback
    def _planer_geaendert(self) -> None:
        self._planen(2)

    @callback
    def _planen(self, sekunden: float) -> None:
        """Mehrere Änderungen kurz hintereinander lösen nur einen Abgleich aus."""
        if self._spaeter:
            self._spaeter()

        @callback
        def los(_: Any) -> None:
            self._spaeter = None
            self.hass.async_create_task(self.abgleichen())

        self._spaeter = async_call_later(self.hass, sekunden, los)

    async def abgleichen(self) -> None:
        async with self._lock:
            for v in self.aktive:
                try:
                    await self._eine(v)
                except (HomeAssistantError, ValueError, KeyError) as err:
                    _LOGGER.warning("Abgleich mit %s fehlgeschlagen: %s", v.get("liste"), err)

    # --- Hilfen --------------------------------------------------------------------------------

    async def _dienst(self, dienst: str, daten: dict[str, Any], liste: str) -> None:
        await self.hass.services.async_call("todo", dienst, daten, target={"entity_id": liste}, blocking=True, context=self._ctx)

    def _verknuepfte(self, v_id: str) -> dict[str, dict[str, Any]]:
        return {
            a["verknuepft"]["uid"]: a
            for a in self.planer.aufgaben.values()
            if (a.get("verknuepft") or {}).get("v") == v_id and a["verknuepft"].get("uid")
        }

    async def _neue_aufgabe(self, v: dict[str, Any], text: str, verknuepft: dict[str, Any] | None) -> None:
        a = await self.planer.speichern(
            {"titel": text, "bereich": v.get("bereich") or "", "person": v["person"], "datum": None}, None
        )
        if verknuepft:
            a["verknuepft"] = verknuepft
            await self.planer._sichern()

    # --- Abgleich einer Verknüpfung ------------------------------------------------------------

    async def _eine(self, v: dict[str, Any]) -> None:
        liste, v_id = v["liste"], v["id"]
        zustand = self.hass.states.get(liste)
        if zustand is None or zustand.state in ("unavailable", "unknown"):
            return
        eintraege = await einkauf.artikel(self.hass, liste, self._ctx)
        nach_uid = {e["uid"]: e for e in eintraege if e.get("uid")}
        jetzt = time.monotonic()

        # Art "eingang": alles Offene in den Planer holen und aus der Liste löschen
        if v["art"] == "eingang":
            for uid, e in nach_uid.items():
                if e["erledigt"] or not e["text"].strip():
                    continue
                await self._neue_aufgabe(v, e["text"], None)
                await self._dienst("remove_item", {"item": [uid]}, liste)
            return

        verkn = self._verknuepfte(v_id)

        # 1. Im Planer gelöschte Aufgaben auch aus der Liste löschen
        weg = [u for u in self._bekannt.get(v_id, set()) - set(verkn) if u in nach_uid]
        if 0 < len(weg) <= MAX_LOESCHEN:
            await self._dienst("remove_item", {"item": weg}, liste)
            self._ignoriert.update(weg)
            for u in weg:
                nach_uid.pop(u, None)
        elif weg:
            _LOGGER.warning("%s Aufgaben auf einmal aus dem Planer verschwunden, %s wird nicht angefasst", len(weg), liste)
            self._ignoriert.update(weg)

        geaendert = False
        # 2. Einträge der Liste mit den verknüpften Aufgaben abgleichen
        for uid, e in nach_uid.items():
            a = verkn.get(uid)
            if a is None:
                if e["erledigt"] or uid in self._ignoriert or not e["text"].strip():
                    continue
                await self._neue_aufgabe(v, e["text"], {"v": v_id, "liste": liste, "uid": uid, "text": e["text"], "erledigt": False})
                continue
            m = a["verknuepft"]
            gesperrt = jetzt - self._gesendet.get(uid, -1e9) < SPERRE_S
            planer_erl = a.get("status") == "erledigt"

            if e["text"] != m["text"] and not gesperrt:
                a["titel"] = e["text"][:200] or a["titel"]
                m["text"] = e["text"]
                geaendert = True
            elif a["titel"] != m["text"]:
                await self._dienst("update_item", {"item": uid, "rename": a["titel"]}, liste)
                m["text"] = a["titel"]
                self._gesendet[uid] = jetzt
                geaendert = True

            if e["erledigt"] != m["erledigt"] and not gesperrt:
                m["erledigt"] = e["erledigt"]
                geaendert = True
                if e["erledigt"] != planer_erl:
                    await self.planer.erledigen(a["id"], e["erledigt"], None)
            elif planer_erl != m["erledigt"]:
                await self._dienst("update_item", {"item": uid, "status": "completed" if planer_erl else "needs_action"}, liste)
                m["erledigt"] = planer_erl
                self._gesendet[uid] = jetzt
                geaendert = True

        # 3. In der Liste gelöschte Einträge: offene Aufgaben löschen, erledigte nur entknüpfen
        fehlen = [a for u, a in verkn.items() if u not in nach_uid and u not in self._ignoriert]
        offen_fehlen = [a for a in fehlen if a.get("status") == "offen"]
        if len(offen_fehlen) > MAX_LOESCHEN or (not nach_uid and len(offen_fehlen) > 1):
            _LOGGER.warning("%s verknüpfte Einträge fehlen in %s, es wird nichts gelöscht", len(offen_fehlen), liste)
        else:
            for a in fehlen:
                if a.get("status") == "offen":
                    self.planer.aufgaben.pop(a["id"], None)
                else:
                    a.pop("verknuepft", None)
                geaendert = True

        # 4. Art "beide": neue Planer-Aufgaben der Person in die Liste schicken
        if v["art"] == "beide":
            for a in list(self.planer.aufgaben.values()):
                if (
                    a.get("verknuepft") or a.get("regel") or a.get("status") != "offen"
                    or a.get("person") != v["person"] or (a.get("erstellt") or "") < (v.get("seit") or "9")
                    or (v.get("bereich") and a.get("bereich") != v["bereich"])
                ):
                    continue
                vorher = set(nach_uid)
                await self._dienst("add_item", {"item": a["titel"]}, liste)
                neu = [x for x in await einkauf.artikel(self.hass, liste, self._ctx) if x["uid"] not in vorher and x["text"] == a["titel"]]
                if neu:
                    nach_uid[neu[0]["uid"]] = neu[0]
                    a["verknuepft"] = {"v": v_id, "liste": liste, "uid": neu[0]["uid"], "text": a["titel"], "erledigt": False}
                    self._gesendet[neu[0]["uid"]] = jetzt
                else:
                    a["verknuepft"] = {"v": v_id, "liste": liste, "uid": "", "text": a["titel"], "erledigt": False}
                geaendert = True

        if geaendert:
            await self.planer._sichern()
        self._bekannt[v_id] = set(self._verknuepfte(v_id))
