"""Bilder und Zeichnungen der Notizen.

Die Kalender-App legt sie hier ab, damit alle Geräte sie sehen und ein verlorenes Handy nichts mitnimmt. Eine Notiz nennt ein
Bild in einer eigenen Zeile mit seiner Nummer („🖼 Bild · 0123456789ab“). Die Dateien liegen in <config>/planer_bilder/ und
sind damit Teil der Home-Assistant-Sicherung. Nur wer eine Notiz mit dem Bild sehen darf, bekommt es.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from http import HTTPStatus
from pathlib import Path
from typing import Any

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .daten import Planer

_LOGGER = logging.getLogger(__name__)

ORDNER = "planer_bilder"
ZEILE = re.compile(r"^(?:🖼\ufe0f? Bild|✏\ufe0f? Zeichnung)(?: \(nur in der App\))? · ([0-9a-f]{12})\s*$", re.MULTILINE)
MAX_FOTO = 8 * 1024 * 1024
MAX_ZEICHNUNG = 4 * 1024 * 1024
MAX_ALLES = 1024 * 1024 * 1024
MAX_BILDER = 3000
# Länger als die 14 nächtlichen Sicherungen: eine wiederhergestellte Notiz findet ihr Bild noch
BEHALTEN_TAGE = 30


class Konflikt(Exception):
    """Die Zeichnung wurde inzwischen woanders geändert."""


def nummern(text: str) -> list[str]:
    return ZEILE.findall(text or "")


def zeichnung_pruefen(roh: bytes) -> bytes:
    """Nimmt nur Striche in der bekannten Form an und schreibt sie neu."""
    try:
        d = json.loads(roh)
        hoehe = float(d["hoehe"])
        striche = []
        for s in d["striche"]:
            p = [int(x) for x in s["p"]]
            dicke = float(s["d"])
            if not math.isfinite(dicke) or len(p) < 2:
                continue
            striche.append({"f": int(s["f"]), "d": dicke, "p": p[: len(p) // 2 * 2]})
        if not math.isfinite(hoehe) or not 0 < hoehe <= 20:
            raise ValueError
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as err:
        raise ValueError("Das ist keine Zeichnung.") from err
    return json.dumps({"hoehe": hoehe, "striche": striche}, separators=(",", ":")).encode()


class Bilder:
    def __init__(self, hass: HomeAssistant, planer: Planer) -> None:
        self.hass = hass
        self.planer = planer
        self._store: Store = Store(hass, 1, "planer.bilder")
        self._alle: dict[str, dict[str, Any]] = {}  # Nummer → foto, v (Fassung der Zeichnung), groesse, von, verwaist
        self._sperre = asyncio.Lock()
        self._ende = None

    @property
    def ordner(self) -> Path:
        return Path(self.hass.config.path(ORDNER))

    async def async_start(self) -> None:
        self._alle = (await self._store.async_load() or {}).get("bilder", {})
        self._ende = async_track_time_change(self.hass, self._nachts, hour=3, minute=40, second=0)

    @callback
    def async_stop(self) -> None:
        if self._ende:
            self._ende()
            self._ende = None

    def _sichtbare(self, benutzer_id: str | None) -> set[str]:
        return {i for n in self.planer.notizen_fuer(benutzer_id) for i in nummern(n.get("text", ""))}

    def fuer(self, benutzer_id: str | None) -> dict[str, dict[str, Any]]:
        """Was es zu den sichtbaren Notizen hier schon gibt; danach entscheidet die App, was fehlt."""
        return {i: {"foto": bool(b.get("foto")), "v": b.get("v", 0)} for i in self._sichtbare(benutzer_id) if (b := self._alle.get(i))}

    def _darf(self, bild_id: str, benutzer_id: str | None) -> bool:
        b = self._alle.get(bild_id)
        return b is not None and (b.get("von") == benutzer_id or bild_id in self._sichtbare(benutzer_id))

    def _datei(self, bild_id: str, teil: str) -> Path:
        return self.ordner / f"{bild_id}.{'jpg' if teil == 'foto' else 'json'}"

    async def lesen(self, bild_id: str, teil: str, benutzer_id: str | None) -> tuple[bytes, int]:
        if not self._darf(bild_id, benutzer_id):
            raise KeyError("Dieses Bild gibt es nicht.")
        async with self._sperre:
            v = self._alle.get(bild_id, {}).get("v", 0)
            try:
                return await self.hass.async_add_executor_job(self._datei(bild_id, teil).read_bytes), v
            except FileNotFoundError as err:
                raise KeyError("Dieses Bild gibt es nicht.") from err

    async def schreiben(self, bild_id: str, teil: str, daten: bytes, basis: int, benutzer_id: str | None) -> int:
        if teil == "foto":
            if len(daten) > MAX_FOTO:
                raise ValueError("Das Bild ist zu groß.")
            if not daten.startswith(b"\xff\xd8\xff"):
                raise ValueError("Das ist kein JPEG-Bild.")
        else:
            if len(daten) > MAX_ZEICHNUNG:
                raise ValueError("Die Zeichnung ist zu groß.")
            daten = await self.hass.async_add_executor_job(zeichnung_pruefen, daten)
        async with self._sperre:
            alt = self._alle.get(bild_id)
            if alt is not None and not self._darf(bild_id, benutzer_id):
                raise PermissionError("Dieses Bild gehört einer anderen Person.")
            b = dict(alt or {"von": benutzer_id, "v": 0, "foto": False, "gr_foto": 0, "gr_zeichnung": 0})
            if teil == "foto" and b["foto"] and await self.hass.async_add_executor_job(self._datei(bild_id, teil).exists):
                return b["v"]  # Fotos ändern sich nie, nur was darauf gezeichnet ist
            if teil == "zeichnung" and b["v"] != basis:
                raise Konflikt
            if alt is None and len(self._alle) >= MAX_BILDER:
                raise ValueError("Zu viele Bilder gespeichert.")
            belegt = sum(x.get("gr_foto", 0) + x.get("gr_zeichnung", 0) for x in self._alle.values())
            if belegt + len(daten) - b.get(f"gr_{teil}", 0) > MAX_ALLES:
                raise ValueError("Der Platz für Bilder ist voll.")
            await self.hass.async_add_executor_job(self._ablegen, self._datei(bild_id, teil), daten)
            b[f"gr_{teil}"] = len(daten)
            if teil == "foto":
                b["foto"] = True
            else:
                b["v"] += 1
            self._alle[bild_id] = b
            await self._store.async_save({"bilder": self._alle})
        self.planer.melden()
        return b["v"]

    @staticmethod
    def _ablegen(datei: Path, daten: bytes) -> None:
        datei.parent.mkdir(parents=True, exist_ok=True)
        tmp = datei.with_name(datei.name + ".tmp")
        tmp.write_bytes(daten)
        tmp.replace(datei)

    async def _nachts(self, _jetzt: datetime) -> None:
        try:
            await self.aufraeumen(dt_util.now().date())
        except OSError as err:
            _LOGGER.error("Aufräumen der Notizbilder fehlgeschlagen: %s", err)

    async def aufraeumen(self, heute: date) -> None:
        """Löscht Bilder, die seit 30 Tagen in keiner Notiz mehr stehen."""
        async with self._sperre:
            gebraucht = {i for n in self.planer.notizen.values() for i in nummern(n.get("text", ""))}
            weg = []
            for i, b in self._alle.items():
                if i in gebraucht:
                    b.pop("verwaist", None)
                elif date.fromisoformat(b.setdefault("verwaist", heute.isoformat())) <= heute - timedelta(days=BEHALTEN_TAGE):
                    weg.append(i)
            await self.hass.async_add_executor_job(self._loeschen, [self._datei(i, t) for i in weg for t in ("foto", "zeichnung")])
            for i in weg:
                del self._alle[i]
            await self._store.async_save({"bilder": self._alle})

    @staticmethod
    def _loeschen(dateien: Iterable[Path]) -> None:
        for d in dateien:
            d.unlink(missing_ok=True)


class BildAnsicht(HomeAssistantView):
    """GET und PUT für ein Foto (JPEG) oder die Striche darauf (JSON)."""

    url = "/api/planer/bild/{bild_id:[0-9a-f]{12}}/{teil:foto|zeichnung}"
    name = "api:planer:bild"

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    def _bilder(self) -> Bilder:
        if (b := self.hass.data.get(DOMAIN, {}).get("bilder")) is None:
            raise web.HTTPServiceUnavailable
        return b

    async def get(self, request: web.Request, bild_id: str, teil: str) -> web.Response:
        try:
            daten, v = await self._bilder().lesen(bild_id, teil, request["hass_user"].id)
        except KeyError:
            return self.json_message("Dieses Bild gibt es nicht.", HTTPStatus.NOT_FOUND)
        return web.Response(
            body=daten,
            content_type="image/jpeg" if teil == "foto" else "application/json",
            headers={"X-Fassung": str(v), "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
        )

    async def put(self, request: web.Request, bild_id: str, teil: str) -> web.Response:
        bilder = self._bilder()
        try:
            basis = int(request.query.get("basis", "0"))
            v = await bilder.schreiben(bild_id, teil, await request.read(), basis, request["hass_user"].id)
        except Konflikt:
            return self.json_message("Inzwischen woanders geändert.", HTTPStatus.CONFLICT)
        except PermissionError as err:
            return self.json_message(str(err), HTTPStatus.FORBIDDEN)
        except ValueError as err:
            return self.json_message(str(err), HTTPStatus.BAD_REQUEST)
        except OSError as err:
            _LOGGER.error("Notizbild konnte nicht gespeichert werden: %s", err)
            return self.json_message("Speichern nicht möglich.", HTTPStatus.INSUFFICIENT_STORAGE)
        return self.json({"v": v})
