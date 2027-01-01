"""Websocket-Befehle für das Panel. Jeder Befehl läuft mit den Rechten des angemeldeten Benutzers."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from . import einkauf, kalender
from .schichtkalender import ist_schicht_termin, ziel_kalender

from .const import DOMAIN
from .daten import Planer

ID = vol.All(str, vol.Length(min=1, max=40))


def _planer(hass: HomeAssistant) -> Planer:
    return hass.data[DOMAIN]["planer"]


def _kalender_fuer(hass: HomeAssistant, benutzer_id: str) -> list[dict[str, Any]]:
    """Kalender, die die Person sieht, mit „schreiben“ = darf dort eintragen."""
    e = _planer(hass).einst(benutzer_id)
    raus = []
    for k in kalender.liste(hass):
        if e["kalender_sehen"] is not None and k["id"] not in e["kalender_sehen"]:
            continue
        darf = k["anlegen"] and (e["kalender_schreiben"] is None or k["id"] in e["kalender_schreiben"])
        raus.append({**k, "schreiben": darf, "loeschen": k["loeschen"] and darf, "angezeigt": k["id"] not in (e["kalender_aus"] or [])})
    return raus


@callback
def async_registrieren(hass: HomeAssistant) -> None:
    daten = hass.data.setdefault(DOMAIN, {})
    if daten.get("ws"):
        return
    for befehl in (
        ws_lesen, ws_abonnieren, ws_speichern, ws_erledigen, ws_loeschen, ws_einstellung,
        ws_termine, ws_kalender_anzeige, ws_schicht_arten, ws_schicht_tage, ws_schicht_rotationen, ws_schicht_einstellung, ws_termin_anlegen, ws_termin_loeschen, ws_woche, ws_allgemein,
        ws_einkauf, ws_einkauf_aktion, ws_notiz_speichern, ws_notiz_loeschen, ws_projekt_speichern, ws_projekt_loeschen,
        ws_ansicht, ws_sicherungen, ws_sichern, ws_wiederherstellen,
    ):
        websocket_api.async_register_command(hass, befehl)
    daten["ws"] = True


def _fehler(connection: websocket_api.ActiveConnection, msg_id: int, err: Exception) -> None:
    code = "unauthorized" if isinstance(err, PermissionError) else "not_found" if isinstance(err, KeyError) else "failed"
    connection.send_error(msg_id, code, str(err).strip("'"))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/lesen"})
@websocket_api.async_response
async def ws_lesen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    p = _planer(hass)
    personen = await p.async_personen()
    user = connection.user
    connection.send_result(
        msg["id"],
        {
            "ich": user.id,
            "admin": user.is_admin,
            "personen": personen,
            "andere_sehen": p.sieht_andere(user.id),
            "einst": p.einst(user.id),
            "schichten": {x["id"]: p.schichtplan(x["id"]) for x in personen if x["id"] == user.id or p.sieht_andere(user.id)},
            "schicht_einst": {
                x["id"]: {
                    "kalender": ziel_kalender(hass, p, x["id"]),
                    "wahl": p.einst(x["id"])["schicht_kalender"],
                    "push": p.einst(x["id"])["schicht_push"],
                    "push_uhr": p.einst(x["id"])["schicht_push_uhr"],
                }
                for x in personen
                if x["id"] == user.id or p.sieht_andere(user.id)
            },
            "schicht_kalender_wahl": [{"id": k["id"], "name": k["name"]} for k in kalender.liste(hass) if k["anlegen"] and k["loeschen"]],
            "einstellungen": {x["id"]: p.einst(x["id"]) for x in personen} if user.is_admin else {},
            "alle_benutzer": p.alle_benutzer if user.is_admin else [],
            "alle_kalender": kalender.liste(hass) if user.is_admin else [],
            "handys": hass.data[DOMAIN]["erinnerungen"].handys() if user.is_admin else [],
            "kalender": _kalender_fuer(hass, user.id),
            "aufgaben": p.fuer(user.id),
            "notizen": p.notizen_fuer(user.id),
            "projekte": p.projekte_fuer(user.id),
            "bilder": hass.data[DOMAIN]["bilder"].fuer(user.id),
            "wochen": p.wochen.get(user.id, {}),
            "gemeinsam_kalender": p.allgemein.get("gemeinsam_kalender"),
            "wetter": p.allgemein.get("wetter"),
            "regeln": p.allgemein.get("regeln", []) if user.is_admin else [],
            "sensoren": p.allgemein.get("sensoren", []) if user.is_admin else [],
            "verknuepfungen": p.allgemein.get("verknuepfungen", []) if user.is_admin else [],
            "farben": p.allgemein.get("farben", {}),
            "einkauf_listen": einkauf.gewaehlte_listen(hass, p.allgemein.get("einkauf_listen")),
            "einkauf_eingestellt": p.allgemein.get("einkauf_listen"),
            "alle_todo": einkauf.alle_listen(hass) if user.is_admin else [],
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/abonnieren"})
@callback
def ws_abonnieren(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Meldet dem Panel jede Änderung (auch von anderen Geräten), damit es neu liest."""

    @callback
    def geaendert() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], {"geaendert": True}))

    connection.subscriptions[msg["id"]] = _planer(hass).zuhoeren(geaendert)
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/speichern", vol.Required("aufgabe"): dict}
)
@websocket_api.async_response
async def ws_speichern(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        a = await _planer(hass).speichern(msg["aufgabe"], connection.user.id)
    except (ValueError, PermissionError) as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], a)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/erledigen", vol.Required("aufgabe_id"): ID, vol.Optional("erledigt", default=True): bool,
     vol.Optional("rueckgaengig"): vol.Schema({vol.Optional("datum"): vol.Any(None, str), vol.Optional("top"): vol.Any(None, int)})}
)
@websocket_api.async_response
async def ws_erledigen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        a = await _planer(hass).erledigen(msg["aufgabe_id"], msg["erledigt"], connection.user.id, msg.get("rueckgaengig"))
    except (KeyError, PermissionError) as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], a)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/loeschen", vol.Required("aufgabe_id"): ID})
@websocket_api.async_response
async def ws_loeschen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        await _planer(hass).loeschen(msg["aufgabe_id"], connection.user.id)
    except PermissionError as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/einstellung", vol.Required("person"): ID, vol.Required("werte"): dict}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_einstellung(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    await _planer(hass).einstellung(msg["person"], msg["werte"])
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/termine", vol.Required("start"): str, vol.Required("ende"): str}
)
@websocket_api.async_response
async def ws_termine(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Termine aller Kalender, die die Person sieht. start/ende als Datum (JJJJ-MM-TT), lokale Zeit."""
    tz = dt_util.get_default_time_zone()
    try:
        start = dt_util.start_of_local_day(dt_util.parse_date(msg["start"]))
        ende = dt_util.start_of_local_day(dt_util.parse_date(msg["ende"])).astimezone(tz)
    except (TypeError, ValueError):
        connection.send_error(msg["id"], "invalid", "Datum ungültig")
        return
    ids = [k["id"] for k in _kalender_fuer(hass, connection.user.id) if k["angezeigt"]]
    # Schicht-Termine, die der Planer selbst eingetragen hat, zeigt er schon als Schicht an
    connection.send_result(msg["id"], [t for t in await kalender.termine(hass, ids, start, ende) if not ist_schicht_termin(t)])


def _darf_plan(hass: HomeAssistant, benutzer_id: str, person: str) -> bool:
    return person == benutzer_id or _planer(hass).sieht_andere(benutzer_id)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/schicht_arten", vol.Required("person"): ID, vol.Required("arten"): [dict]}
)
@websocket_api.async_response
async def ws_schicht_arten(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if not _darf_plan(hass, connection.user.id, msg["person"]):
        connection.send_error(msg["id"], "unauthorized", "Kein Zugriff auf diesen Schichtplan")
        return
    ergebnis = await _planer(hass).schicht_arten(msg["person"], msg["arten"])
    _schicht_abgleich(hass, msg["person"])
    connection.send_result(msg["id"], ergebnis)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/schicht_tage", vol.Required("person"): ID, vol.Required("tage"): dict}
)
@websocket_api.async_response
async def ws_schicht_tage(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Tage setzen: {"2026-11-16": "frueh", "2026-11-17": null} (null = Schicht entfernen)."""
    if not _darf_plan(hass, connection.user.id, msg["person"]):
        connection.send_error(msg["id"], "unauthorized", "Kein Zugriff auf diesen Schichtplan")
        return
    ergebnis = await _planer(hass).schicht_tage(msg["person"], msg["tage"])
    _schicht_abgleich(hass, msg["person"])
    connection.send_result(msg["id"], ergebnis)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/schicht_rotationen", vol.Required("person"): ID, vol.Required("rotationen"): [dict]}
)
@websocket_api.async_response
async def ws_schicht_rotationen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Gespeicherte Schichtrotationen einer Person ersetzen (die Tage kommen über schicht_tage)."""
    if not _darf_plan(hass, connection.user.id, msg["person"]):
        connection.send_error(msg["id"], "unauthorized", "Kein Zugriff auf diesen Schichtplan")
        return
    connection.send_result(msg["id"], await _planer(hass).schicht_rotationen(msg["person"], msg["rotationen"]))


def _schicht_abgleich(hass: HomeAssistant, person: str) -> None:
    if sk := hass.data.get(DOMAIN, {}).get("schichtkalender"):
        sk.vormerken(person)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/schicht_einstellung",
        vol.Required("person"): ID,
        vol.Required("werte"): {
            vol.Optional("schicht_kalender"): vol.Any(None, str),
            vol.Optional("schicht_push"): vol.Any(None, str),
            vol.Optional("schicht_push_uhr"): str,
        },
    }
)
@websocket_api.async_response
async def ws_schicht_einstellung(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Jede Person stellt Kalender und Erinnerung für ihre Schichten selbst ein (Admins für alle)."""
    if msg["person"] != connection.user.id and not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "Das darf nur die Person selbst einstellen")
        return
    await _planer(hass).einstellung(msg["person"], msg["werte"])
    if "schicht_kalender" in msg["werte"]:
        _schicht_abgleich(hass, msg["person"])
    connection.send_result(msg["id"], {"ok": True, "kalender": ziel_kalender(hass, _planer(hass), msg["person"])})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/kalender_anzeige", vol.Required("aus"): [str]}
)
@websocket_api.async_response
async def ws_kalender_anzeige(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Jede Person wählt selbst, welche ihrer Kalender angezeigt werden (gilt nur für sie)."""
    await _planer(hass).einstellung(connection.user.id, {"kalender_aus": msg["aus"]})
    connection.send_result(msg["id"], {"ok": True})


def _darf(hass: HomeAssistant, benutzer_id: str, kid: str, art: str) -> bool:
    return any(k["id"] == kid and k[art] for k in _kalender_fuer(hass, benutzer_id))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/termin_anlegen",
        vol.Required("kalender"): str,
        vol.Required("termin"): dict,
    }
)
@websocket_api.async_response
async def ws_termin_anlegen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if not _darf(hass, connection.user.id, msg["kalender"], "schreiben"):
        connection.send_error(msg["id"], "unauthorized", "In diesen Kalender darfst du nicht eintragen.")
        return
    try:
        await kalender.anlegen(hass, msg["kalender"], msg["termin"])
    except (HomeAssistantError, vol.Invalid, ValueError, KeyError) as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/termin_loeschen",
        vol.Required("kalender"): str,
        vol.Required("uid"): str,
        vol.Optional("recurrence_id"): vol.Any(None, str),
        vol.Optional("alle_folgenden", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_termin_loeschen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if not _darf(hass, connection.user.id, msg["kalender"], "loeschen"):
        connection.send_error(msg["id"], "unauthorized", "In diesem Kalender darfst du nicht löschen.")
        return
    try:
        await kalender.loeschen(hass, msg["kalender"], msg["uid"], msg.get("recurrence_id"), msg["alle_folgenden"])
    except (HomeAssistantError, ValueError) as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/woche",
        vol.Required("kw"): str,
        vol.Required("ziele"): list,
        vol.Optional("notiz", default=""): str,
    }
)
@websocket_api.async_response
async def ws_woche(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Wochenziele (höchstens drei) und Notiz der angemeldeten Person für eine Kalenderwoche."""
    try:
        e = await _planer(hass).woche(connection.user.id, msg["kw"], msg["ziele"], msg["notiz"])
    except ValueError as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], e)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/allgemein", vol.Required("werte"): dict})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_allgemein(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    await _planer(hass).allgemein_setzen(msg["werte"])
    if "regeln" in msg["werte"] and (auto := hass.data[DOMAIN].get("automatik")):
        auto.neu_laden()
    if "verknuepfungen" in msg["werte"] and (verkn := hass.data[DOMAIN].get("verknuepfungen")):
        verkn.neu_laden()
    if "sensoren" in msg["werte"] and (abgleich := hass.data[DOMAIN].get("sensoren_abgleichen")):
        abgleich()
    connection.send_result(msg["id"], {"ok": True})


def _einkauf_erlaubt(hass: HomeAssistant, liste: str) -> None:
    p = _planer(hass)
    if liste not in {x["id"] for x in einkauf.gewaehlte_listen(hass, p.allgemein.get("einkauf_listen"))}:
        raise PermissionError("Diese Liste ist im Planer nicht freigegeben.")


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/einkauf", vol.Required("liste"): str})
@websocket_api.async_response
async def ws_einkauf(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        _einkauf_erlaubt(hass, msg["liste"])
        connection.send_result(msg["id"], await einkauf.artikel(hass, msg["liste"], connection.context(msg)))
    except (PermissionError, KeyError, ValueError, HomeAssistantError) as err:
        _fehler(connection, msg["id"], err)


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/einkauf_aktion",
    vol.Required("liste"): str,
    vol.Required("art"): vol.In(["hinzufuegen", "erledigt", "offen", "loeschen"]),
    vol.Optional("text"): str,
    vol.Optional("beschreibung"): str,
    vol.Optional("uid"): str,
})
@websocket_api.async_response
async def ws_einkauf_aktion(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        _einkauf_erlaubt(hass, msg["liste"])
        await einkauf.aktion(hass, msg["liste"], msg["art"], msg, connection.context(msg))
        connection.send_result(msg["id"], {"ok": True})
    except (PermissionError, KeyError, ValueError, HomeAssistantError) as err:
        _fehler(connection, msg["id"], err)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/notiz_speichern", vol.Required("notiz"): dict})
@websocket_api.async_response
async def ws_notiz_speichern(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        n = await _planer(hass).notiz_speichern(msg["notiz"], connection.user.id)
    except (ValueError, PermissionError) as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], n)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/notiz_loeschen", vol.Required("notiz_id"): ID})
@websocket_api.async_response
async def ws_notiz_loeschen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        await _planer(hass).notiz_loeschen(msg["notiz_id"], connection.user.id)
    except PermissionError as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/ansicht",
        vol.Optional("aufgaben_sortierung"): str,
        vol.Optional("ausgeblendete_tags"): [str],
    }
)
@websocket_api.async_response
async def ws_ansicht(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Sortierung und ausgeblendete Hashtags der Aufgabenlisten, gilt nur für die angemeldete Person."""
    werte = {k: msg[k] for k in ("aufgaben_sortierung", "ausgeblendete_tags") if k in msg}
    await _planer(hass).einstellung(connection.user.id, werte)
    connection.send_result(msg["id"], {"ok": True})


def _sicherung(hass: HomeAssistant):
    return hass.data[DOMAIN]["sicherung"]


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/sicherungen"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_sicherungen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    connection.send_result(msg["id"], await _sicherung(hass).liste())


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/sichern"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_sichern(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        name = await _sicherung(hass).sichern()
    except OSError as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"name": name, "liste": await _sicherung(hass).liste()})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/wiederherstellen", vol.Required("name"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_wiederherstellen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        await _sicherung(hass).wiederherstellen(msg["name"])
    except (ValueError, OSError) as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"ok": True, "liste": await _sicherung(hass).liste()})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/projekt_speichern", vol.Required("projekt"): dict})
@websocket_api.async_response
async def ws_projekt_speichern(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        p = await _planer(hass).projekt_speichern(msg["projekt"], connection.user.id)
    except (ValueError, KeyError, PermissionError) as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], p)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/projekt_loeschen", vol.Required("projekt_id"): ID, vol.Optional("schritte", default=False): bool}
)
@websocket_api.async_response
async def ws_projekt_loeschen(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        await _planer(hass).projekt_loeschen(msg["projekt_id"], msg["schritte"], connection.user.id)
    except PermissionError as err:
        _fehler(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"ok": True})
