"""Routines that run by the clock or the sun, and the daily report."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta
import logging
from typing import TYPE_CHECKING

from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.util import dt as dt_util

from .logic import ModeRunner, entity_areas

if TYPE_CHECKING:
    from . import Manager

_LOGGER = logging.getLogger(__name__)
# a routine whose minute passed longer ago than this (server was off) is skipped, not run late
LATE = timedelta(minutes=5)


def due_at(hass: HomeAssistant, at: str, offset: int, day: date) -> datetime | None:
    """The moment something is due on a local day. None when the sun does not rise or set."""
    if at in ("sunrise", "sunset"):
        moment = get_astral_event_date(hass, at, day)
        return moment + timedelta(minutes=offset) if moment else None
    hour, minute = map(int, at.split(":"))
    local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=dt_util.get_default_time_zone())
    return dt_util.as_utc(local)


def next_run(hass: HomeAssistant, routine: dict, now: datetime) -> datetime | None:
    """When a routine runs next, or None when it is off."""
    if not routine["on"] or not routine["days"]:
        return None
    today = dt_util.as_local(now).date()
    for n in range(8):
        day = today + timedelta(days=n)
        if day.weekday() in routine["days"]:
            moment = due_at(hass, routine["at"], routine.get("offset", 0), day)
            if moment and moment > now:
                return moment
    return None


def report_text(hass: HomeAssistant, config: dict, problems: list[dict], t: Callable[[str], str] = str) -> str:
    """The daily report in a few short sentences, each one translated by t."""
    lights = sum(hass.states.is_state(e, "on") for e in entity_areas(hass, "light"))
    out = [f"{lights} limyè limen." if lights else "Tout limyè etenn."]
    alarm = config.get("alarm") or next(iter(entity_areas(hass, "alarm_control_panel")), None)
    if alarm and (state := hass.states.get(alarm)):
        out.append(
            "Alam nan limen." if state.state.startswith("armed") else "Alam nan etenn." if state.state == "disarmed"
            else "Alam nan ap sonnen!" if state.state == "triggered" else "Alam nan pa reponn." if state.state in ("unavailable", "unknown") else ""
        )
    open_ = [
        s.attributes.get("friendly_name", s.entity_id)
        for s in hass.states.async_all(("binary_sensor", "cover", "lock"))
        if (s.domain == "lock" and s.state == "unlocked")
        or (s.domain == "binary_sensor" and s.state == "on" and s.attributes.get("device_class") in ("door", "garage_door"))
        or (s.domain == "cover" and s.state == "open" and s.attributes.get("device_class") in ("garage", "door", "gate"))
    ]
    if open_:
        out.append(f"Louvri: {', '.join(open_[:4])}{'...' if len(open_) > 4 else ''}.")
    out += [p["text"] for p in problems[:4]] or ["Pa gen anyen pou repare."]
    return " ".join(t(x) for x in out if x)


class Scheduler:
    def __init__(self, hass: HomeAssistant, manager: Manager) -> None:
        self.hass, self.manager = hass, manager
        self.last = dt_util.utcnow()

    def start(self) -> Callable[[], None]:
        return async_track_time_change(self.hass, self._tick, second=1)

    async def _tick(self, _now: datetime) -> None:
        await self.catch_up(dt_util.utcnow())

    async def catch_up(self, now: datetime) -> None:
        """Run everything that came due since the last look, once each."""
        since, self.last = max(self.last, now - LATE), now
        today = dt_util.as_local(now).date()

        def due(at: str, offset: int, days: list[int]) -> bool:
            for day in (today - timedelta(days=1), today, today + timedelta(days=1)):
                if day.weekday() in days and (moment := due_at(self.hass, at, offset, day)) and since < moment <= now:
                    return True
            return False

        for routine in list(self.manager.config["routines"]):
            if routine["on"] and due(routine["at"], routine.get("offset", 0), routine["days"]):
                try:
                    await self.run(routine)
                except Exception:  # noqa: BLE001 - one routine must not stop the others
                    _LOGGER.exception("Routine failed")
        report = self.manager.config["report"]
        if report["on"] and due(report["at"], 0, [0, 1, 2, 3, 4, 5, 6]):
            await self.report()

    async def report(self) -> int:
        return await self.manager.notify(report_text(self.hass, self.manager.config, self.manager.problems, self.manager.t), raw=True)

    async def run(self, routine: dict) -> dict:
        do, runner = routine["do"], ModeRunner(self.hass, self.manager.config, Context())
        alarm = None
        if do["type"] == "mode":
            alarm = (await runner.run(do["mode"]))["alarm"]
            self.manager.set_mode(do["mode"])
        elif do["type"] == "room":
            ids = [e for e, area in entity_areas(self.hass, "light").items() if area == do["area"]]
            if do["level"]:
                await runner.call("light", "turn_on", ids, brightness_pct=do["level"])
            else:
                await runner.call("light", "turn_off", ids)
        else:
            await runner.call(do["entity_id"].split(".")[0], "turn_on" if do["on"] else "turn_off", [do["entity_id"]])
        text = f"Woutin «{routine['name']}» fèt."
        if runner.failed:
            text = f"Woutin «{routine['name']}»: {len(runner.failed)} aparèy pa reponn."
        self.manager.note(text)
        self.manager.save()
        if alarm in ("code_required", "failed"):
            why = "li bezwen yon kòd" if alarm == "code_required" else "li pa reponn byen"
            await self.manager.notify(f"Woutin «{routine['name']}» fèt, men alam nan pa limen: {why}.", urgent=True)
        elif runner.failed:
            await self.manager.notify(text)
        return {"alarm": alarm, "failed": runner.failed}
