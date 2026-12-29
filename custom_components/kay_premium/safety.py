"""What the house does by itself when a detector finds water, smoke or gas."""

from __future__ import annotations

from homeassistant.core import Context, HomeAssistant, State

from .logic import ModeRunner, entity_areas


async def react(hass: HomeAssistant, config: dict, state: State) -> list[str]:
    """Returns what was done. With gas nothing is switched: a switch can make a spark."""
    kind, conf = state.attributes.get("device_class"), config["safety"]
    runner, done = ModeRunner(hass, config, Context()), []
    if kind in ("smoke", "carbon_monoxide", "moisture") and conf["lights"]:
        await runner.call("light", "turn_on", list(entity_areas(hass, "light")))
        done.append("lights")
    if kind == "moisture" and conf["valves"]:
        await runner.call("valve", "close_valve", conf["valves"])
        done.append("valve_failed" if any(e in runner.failed for e in conf["valves"]) else "valve")
    return done
