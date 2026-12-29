"""Vacation mode: evening lights that come and go as if people were home."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta
import logging
from random import Random
from typing import TYPE_CHECKING

from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Context, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .logic import ModeRunner, entity_areas, room_kind
from .routines import due_at

if TYPE_CHECKING:
    from . import Manager

_LOGGER = logging.getLogger(__name__)


def evening(seed: str, day: date, start: datetime, end: datetime, rooms: dict[str, str]) -> list[tuple[datetime, datetime, str]]:
    """Which room is lit when. The same day always gives the same plan, so a restart changes nothing."""
    rng = Random(f"{seed}{day}")
    minutes = int((end - start).total_seconds() // 60)
    if minutes < 20:
        return []
    out: list[tuple[datetime, datetime, str]] = []

    def add(area: str, first: float, length: float) -> None:
        a, b = start + timedelta(minutes=max(0, int(first))), start + timedelta(minutes=min(minutes, int(first + length)))
        if b > a:
            out.append((a, b, area))

    by_kind = {k: sorted(a for a, kind in rooms.items() if kind == k) for k in "skcto"}
    living = by_kind["s"] or by_kind["o"] or by_kind["k"]
    if living:
        add(rng.choice(living), rng.uniform(0, 15), minutes * rng.uniform(0.7, 0.85))
    if by_kind["k"]:
        add(rng.choice(by_kind["k"]), rng.uniform(5, minutes * 0.3), rng.uniform(20, 50))
    if by_kind["t"]:
        for _ in range(rng.randint(1, 3)):
            add(rng.choice(by_kind["t"]), rng.uniform(minutes * 0.1, minutes * 0.95), rng.uniform(4, 10))
    if by_kind["c"]:
        length = rng.uniform(20, 45)
        add(rng.choice(by_kind["c"]), minutes - length, length)
    return out


class Vacation:
    def __init__(self, hass: HomeAssistant, manager: Manager) -> None:
        self.hass, self.manager = hass, manager

    @property
    def conf(self) -> dict:
        return self.manager.config["vacation"]

    def start(self) -> Callable[[], None]:
        @callback
        def person(data: dict) -> bool:
            new, old = data["new_state"], data["old_state"]
            return (
                self.conf["on"] and new is not None and new.domain == "person" and new.state == "home"
                and old is not None and old.state not in ("home", "unknown", "unavailable")
            )

        async def back(_event: Event) -> None:
            if not self.conf["on"]:
                return
            self.manager.config = {**self.manager.config, "vacation": {**self.conf, "on": False}}
            # someone is in the house now: leave the lights as they are
            self.manager.lit = []
            self.manager.note("Yon moun tounen. Mòd vakans lan etenn.")
            self.manager.changed()
            await self.manager.notify("Yon moun tounen. Mòd vakans lan etenn.")

        stops = [async_track_time_change(self.hass, self._tick, second=5), self.hass.bus.async_listen(EVENT_STATE_CHANGED, back, event_filter=person)]
        return lambda: [s() for s in stops] and None

    async def _tick(self, _now: datetime) -> None:
        await self.look(dt_util.utcnow())

    def wanted(self, now: datetime) -> set[str]:
        if not self.conf["on"]:
            return set()
        day = dt_util.as_local(now).date()
        rng = Random(f"{self.manager.seed}{day}edge")
        sunset = due_at(self.hass, "sunset", rng.randint(-5, 20), day) or due_at(self.hass, "18:30", 0, day)
        end = due_at(self.hass, self.conf["until"], 0, day) + timedelta(minutes=rng.randint(-15, 15))
        areas, reg = {}, ar.async_get(self.hass)
        for area_id in {a for a in entity_areas(self.hass, "light").values() if a}:
            if (area := reg.async_get_area(area_id)) and not self.manager.config["rooms"].get(area_id, {}).get("hide"):
                areas[area_id] = room_kind(area, self.manager.config)
        return {area for a, b, area in evening(self.manager.seed, day, sunset, end, areas) if a <= now < b}

    async def look(self, now: datetime) -> None:
        want, lit = self.wanted(now), set(self.manager.lit)
        if want == lit:
            return
        lights = entity_areas(self.hass, "light")
        runner = ModeRunner(self.hass, self.manager.config, Context())
        # remember first: a restart in the middle must still turn off what this mode turned on
        self.manager.lit = sorted(want)
        self.manager.save()
        await runner.call("light", "turn_off", [e for e, a in lights.items() if a in lit - want])
        await runner.call("light", "turn_on", [e for e, a in lights.items() if a in want - lit])
