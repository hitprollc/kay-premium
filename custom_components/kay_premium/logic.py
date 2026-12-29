"""Rooms, one-touch modes and the watcher. No secret is ever stored or logged."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import timedelta
import logging
import unicodedata

from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant, State
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from .const import KIND_WORDS

_LOGGER = logging.getLogger(__name__)
OFFLINE_AFTER = timedelta(minutes=15)
AWAY_AFTER = timedelta(minutes=5)
LOW_BATTERY = 20
URGENT = {
    "moisture": "Dlo ap koule",
    "smoke": "Lafimen",
    "gas": "Gaz",
    "carbon_monoxide": "Monoksid kabòn",
}


def flat(text: str) -> str:
    """Lower case without accents."""
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c)).strip()


def kind_of(name: str) -> str:
    """Guess the kind of a room from its name; 'o' when nothing fits."""
    name = flat(name)
    return next((k for k, words in KIND_WORDS if any(w in name for w in words)), "o")


def room_kind(area: ar.AreaEntry, config: dict) -> str:
    return config["rooms"].get(area.id, {}).get("kind") or kind_of(area.name)


def entity_areas(hass: HomeAssistant, domain: str) -> dict[str, str | None]:
    """Every usable entity of a domain with its area."""
    ents, devs = er.async_get(hass), dr.async_get(hass)
    out: dict[str, str | None] = {}
    for state in hass.states.async_all(domain):
        entry = ents.async_get(state.entity_id)
        area = None
        if entry:
            if entry.hidden_by or entry.entity_category:
                continue
            area = entry.area_id
            if area is None and entry.device_id and (dev := devs.async_get(entry.device_id)):
                area = dev.area_id
        out[state.entity_id] = area
    return out


class ModeRunner:
    """Runs a mode. One device that fails never stops the others."""

    def __init__(self, hass: HomeAssistant, config: dict, context: Context) -> None:
        self.hass, self.config, self.context = hass, config, context
        self.failed: list[str] = []

    async def call(self, domain: str, service: str, ids: Iterable[str], **data) -> None:
        for entity_id in ids:
            state = self.hass.states.get(entity_id)
            if state is None or state.state == STATE_UNAVAILABLE:
                continue
            try:
                await self.hass.services.async_call(domain, service, {ATTR_ENTITY_ID: entity_id, **data}, blocking=True, context=self.context)
            except Exception as err:  # noqa: BLE001 - report it and carry on with the rest
                _LOGGER.warning("%s.%s failed for %s: %s", domain, service, entity_id, type(err).__name__)
                self.failed.append(entity_id)

    async def lights(self, wanted: dict[str, int]) -> None:
        """Set lights by kind of room (percent); every other light goes off."""
        areas = ar.async_get(self.hass)
        main = self.config.get("main_area")
        off, on = [], {}
        for entity_id, area_id in entity_areas(self.hass, "light").items():
            area = areas.async_get_area(area_id) if area_id else None
            kind = room_kind(area, self.config) if area else None
            if main and "s" in wanted:
                kind = "s" if area_id == main else (None if kind == "s" else kind)
            if level := wanted.get(kind or ""):
                on.setdefault(level, []).append(entity_id)
            elif self.hass.states.is_state(entity_id, STATE_ON):
                off.append(entity_id)
        await self.call("light", "turn_off", off)
        for level, ids in on.items():
            await self.call("light", "turn_on", ids, brightness_pct=level)

    async def media_off(self) -> None:
        await self.call("media_player", "turn_off", [
            e for e in entity_areas(self.hass, "media_player")
            if self.hass.states.get(e).state not in (STATE_OFF, STATE_UNAVAILABLE, "standby")
            and self.hass.states.get(e).attributes.get("supported_features", 0) & 256
        ])

    async def arm(self, away: bool, code: str | None) -> str:
        """Arm the alarm. Returns ok, none, already, code_required or failed."""
        alarm = self.config.get("alarm") or next(iter(entity_areas(self.hass, "alarm_control_panel")), None)
        state = self.hass.states.get(alarm) if alarm else None
        if state is None or state.state == STATE_UNAVAILABLE:
            return "none"
        if state.state != "disarmed":
            return "already"
        features = state.attributes.get("supported_features", 0)
        service = "alarm_arm_away" if away else ("alarm_arm_night" if features & 4 else "alarm_arm_home")
        if not features & {"alarm_arm_away": 2, "alarm_arm_night": 4, "alarm_arm_home": 1}[service]:
            return "none"
        if state.attributes.get("code_arm_required") and state.attributes.get("code_format") and not code:
            return "code_required"
        before = len(self.failed)
        await self.call("alarm_control_panel", service, [alarm], **({"code": code} if code else {}))
        return "ok" if len(self.failed) == before else "failed"

    async def run(self, mode: str, code: str | None = None) -> dict:
        alarm = None
        if mode == "fim":
            await self.lights({"s": 15})
            if tv := self.config.get("tv"):
                await self.call("media_player", "turn_on", [tv])
        elif mode == "sware":
            await self.lights({"s": 65, "k": 45, "l": 80})
        elif mode == "domi":
            await self.lights({})
            await self.media_off()
            alarm = await self.arm(False, code)
        elif mode == "soti":
            await self.lights({})
            await self.media_off()
            await self.call("switch", "turn_off", self.config["away_plugs"])
            alarm = await self.arm(True, code)
        else:
            await self.lights({})
            await self.media_off()
        return {"mode": mode, "alarm": alarm, "failed": self.failed}


def _name(state: State) -> str:
    return state.attributes.get("friendly_name") or state.entity_id


def nobody_home(hass: HomeAssistant) -> bool:
    """True when every tracked person has been away for a while."""
    people = [p for p in hass.states.async_all("person") if p.state not in ("unknown", STATE_UNAVAILABLE)]
    now = dt_util.utcnow()
    return bool(people) and all(p.state != "home" and now - p.last_changed > AWAY_AFTER for p in people)


def presence(hass: HomeAssistant, people: list[str]) -> str:
    """home, away, or unknown. One unsure phone is enough to say unknown."""
    states = [hass.states.get(p) for p in people]
    if not states or any(s is None or s.state in ("unknown", STATE_UNAVAILABLE) for s in states):
        return "unknown"
    return "home" if any(s.state == "home" for s in states) else "away"


def find_problems(hass: HomeAssistant, config: dict, started: bool) -> list[dict]:
    """What needs attention now, most urgent first."""
    watch, out, now = config["watch"], [], dt_util.utcnow()
    ents, devs = er.async_get(hass), dr.async_get(hass)

    def add(key: str, text: str, level: str, entity_id: str | None = None, action: str | None = None) -> None:
        out.append({"key": key, "text": text, "level": level, "entity_id": entity_id, "action": action})

    for s in hass.states.async_all("binary_sensor"):
        if s.state == STATE_ON and (what := URGENT.get(s.attributes.get("device_class"))):
            add(f"urgent:{s.entity_id}", f"{what}: {_name(s)}. Al verifye touswit.", "urgent", s.entity_id)
    for s in hass.states.async_all("alarm_control_panel"):
        if s.state == "triggered":
            add(f"alarm:{s.entity_id}", f"Alam nan ap sonnen: {_name(s)}.", "urgent", s.entity_id)
    if nobody_home(hass):
        if watch.get("open"):
            for s in hass.states.async_all(("binary_sensor", "cover", "lock")):
                dc = s.attributes.get("device_class")
                if (s.domain == "binary_sensor" and s.state == STATE_ON and dc in ("door", "window", "garage_door", "opening")) or (
                    s.domain == "cover" and s.state == "open" and dc in ("garage", "door", "gate")
                ) or (s.domain == "lock" and s.state == "unlocked"):
                    add(f"open:{s.entity_id}", f"{_name(s)} louvri, epi pa gen moun lakay la.", "warn", s.entity_id)
        if watch.get("lights"):
            on = [e for e in entity_areas(hass, "light") if hass.states.is_state(e, STATE_ON)]
            if on:
                add("lights", f"{len(on)} limyè rete limen, epi pa gen moun lakay la.", "warn", None, "lights_off")
    if watch.get("battery"):
        for s in hass.states.async_all(("sensor", "binary_sensor")):
            if s.attributes.get("device_class") != "battery":
                continue
            if s.domain == "binary_sensor":
                if s.state == STATE_ON:
                    add(f"battery:{s.entity_id}", f"{_name(s)}: batri a fèb.", "info", s.entity_id, "todo")
                continue
            try:
                level = float(s.state)
            except ValueError:
                continue
            if level <= LOW_BATTERY:
                add(f"battery:{s.entity_id}", f"{_name(s)}: batri a rete {level:.0f} %.", "info", s.entity_id, "todo")
    if watch.get("offline") and started:
        by_device: dict[str, list[State]] = {}
        for s in hass.states.async_all():
            entry = ents.async_get(s.entity_id)
            if entry and entry.device_id and not entry.disabled_by:
                by_device.setdefault(entry.device_id, []).append(s)
        for device_id, states in by_device.items():
            if all(s.state == STATE_UNAVAILABLE and now - s.last_changed > OFFLINE_AFTER for s in states):
                dev = devs.async_get(device_id)
                name = (dev and (dev.name_by_user or dev.name)) or _name(states[0])
                add(f"offline:{device_id}", f"{name} pa reponn.", "warn", states[0].entity_id)
    order = {"urgent": 0, "warn": 1, "info": 2}
    return sorted(out, key=lambda f: order[f["level"]])
