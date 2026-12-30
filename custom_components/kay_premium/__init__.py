"""Kay Premium: a premium Creole dashboard, one-touch modes and a watcher."""

from __future__ import annotations

import base64
import binascii
from copy import deepcopy
from datetime import datetime, timedelta
import logging
from pathlib import Path
import secrets

from homeassistant.components import frontend, panel_custom, webhook, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_STATE_CHANGED, Platform
from homeassistant.core import Event, HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar, config_validation as cv, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

try:
    import probatio as vol
except ImportError:  # Home Assistant before the switch to probatio
    import voluptuous as vol

from .assistant import Assistant
from .auto import AutoArm
from .bell import SIGNAL_BELL, TRIGGERS, Bell
from .const import DEFAULT_CONFIG, DOMAIN, GROUPS, MODES, PANEL_URL, STATIC_URL, VERSION
from .handover import ReportView
from .i18n import LANGS, Words
from .journal import Journal
from .logic import URGENT, ModeRunner, entity_areas, find_problems, room_kind
from .people import CAN, allowed, profile, require
from .power import Power, find as find_power
from .routines import Scheduler, next_run
from .safety import react
from .sharing import GUEST_DOMAINS, HOME_PATH, GuestView, HomeReporter, HomeView, live, new_key, silent_homes
from .vacation import Vacation
from .vision import Vision
from .voice import engine_for, language, transcribe
from .whatsapp import WhatsApp
from .backup import tell as tell_backup
from .cloud import Cloud

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.SENSOR]
CHECK_EVERY = timedelta(minutes=5)
SIGNAL = f"{DOMAIN}_update"
ACTION_LIGHTS = "KAY_PREMIUM_LIGHTS_OFF"

_ID = vol.Any(None, cv.entity_id)
_CLOCK = vol.Match(r"^([01]\d|2[0-3]):[0-5]\d$")
_ROUTINE = {
    vol.Required("id"): cv.slug,
    vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=60)),
    vol.Required("on"): cv.boolean,
    vol.Required("at"): vol.Any("sunrise", "sunset", _CLOCK),
    vol.Optional("offset", default=0): vol.All(vol.Coerce(int), vol.Range(min=-180, max=180)),
    vol.Required("days"): [vol.All(vol.Coerce(int), vol.Range(min=0, max=6))],
    vol.Required("do"): vol.Any(
        {vol.Required("type"): "mode", vol.Required("mode"): vol.In(MODES)},
        {vol.Required("type"): "room", vol.Required("area"): cv.string, vol.Required("level"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100))},
        {vol.Required("type"): "switch", vol.Required("entity_id"): cv.entity_domain(["switch", "fan", "light"]), vol.Required("on"): cv.boolean},
    ),
}
BRAND_SCHEMA = {
    vol.Optional("name"): vol.All(cv.string, vol.Length(max=40)),
    vol.Optional("phone"): vol.All(cv.string, vol.Length(max=40)),
    vol.Optional("mail"): vol.All(cv.string, vol.Length(max=80)),
    vol.Optional("color"): vol.Match(r"^(#[0-9a-f]{6})?$"),
    vol.Optional("logo"): vol.All(vol.Length(max=200_000), vol.Match(r"^(data:image/(png|jpeg);base64,[A-Za-z0-9+/]+=*)?$")),
    vol.Optional("note"): vol.All(cv.string, vol.Length(max=800)),
}
SAVE_SCHEMA = {
    vol.Optional("theme"): cv.string,
    vol.Optional("rooms"): {cv.string: {vol.Optional("kind"): vol.In(["", "s", "k", "c", "t", "l", "o"]), vol.Optional("hide"): cv.boolean}},
    vol.Optional("main_area"): vol.Any(None, cv.string),
    vol.Optional("tv"): _ID,
    vol.Optional("alarm"): _ID,
    vol.Optional("power"): _ID,
    vol.Optional("todo"): _ID,
    vol.Optional("notify"): [cv.slug],
    vol.Optional("away_plugs"): [cv.entity_id],
    vol.Optional("routines"): vol.All([_ROUTINE], vol.Length(max=40)),
    vol.Optional("report"): {vol.Optional("on"): cv.boolean, vol.Optional("at"): _CLOCK},
    vol.Optional("ai"): {vol.Optional("agent"): vol.Any(None, cv.entity_domain("conversation"))},
    vol.Optional("lang"): vol.In(list(LANGS)),
    vol.Optional("cam"): {
        vol.Optional("on"): cv.boolean,
        vol.Optional("when"): vol.In(["always", "away", "night"]),
        vol.Optional("ai"): vol.Any(None, cv.entity_domain("ai_task")),
        vol.Optional("pairs"): vol.All([{vol.Required("sensor"): cv.entity_domain("binary_sensor"), vol.Required("camera"): cv.entity_domain("camera")}], vol.Length(max=20)),
    },
    vol.Optional("vacation"): {vol.Optional("on"): cv.boolean, vol.Optional("until"): vol.Match(r"^2[0-3]:[0-5]\d$")},
    vol.Optional("safety"): {vol.Optional("lights"): cv.boolean, vol.Optional("all_phones"): cv.boolean, vol.Optional("valves"): [cv.entity_domain("valve")]},
    vol.Optional("energy"): {
        vol.Optional("price"): vol.All(vol.Coerce(float), vol.Range(min=0, max=100000)),
        vol.Optional("limit"): vol.All(vol.Coerce(int), vol.Range(min=0, max=50000)),
        vol.Optional("minutes"): vol.All(vol.Coerce(int), vol.Range(min=5, max=1440)),
    },
    vol.Optional("voice"): {vol.Optional("stt"): vol.Any(None, cv.entity_domain("stt"))},
    vol.Optional("blackout"): {
        vol.Optional("on"): cv.boolean,
        vol.Optional("sensor"): vol.Any(None, cv.entity_domain(["binary_sensor", "sensor"])),
        vol.Optional("battery"): vol.Any(None, cv.entity_domain("sensor")),
        vol.Optional("plugs"): vol.All([cv.entity_domain(["switch", "light", "fan"])], vol.Length(max=40)),
        vol.Optional("gap"): vol.All(vol.Coerce(int), vol.Range(min=1, max=300)),
    },
    vol.Optional("bell"): {
        vol.Optional("on"): cv.boolean,
        vol.Optional("bells"): vol.All([{vol.Required("sensor"): cv.entity_domain(list(TRIGGERS)), vol.Required("camera"): vol.Any(None, cv.entity_domain("camera"))}], vol.Length(max=10)),
        vol.Optional("tvs"): vol.All([cv.entity_domain("media_player")], vol.Length(max=10)),
    },
    vol.Optional("brand"): BRAND_SCHEMA,
    vol.Optional("profiles"): {
        cv.string: {
            vol.Required("kind"): vol.In(["parent", "child", "staff", "other"]),
            vol.Required("rooms"): vol.Any(None, [cv.string]),
            vol.Required("can"): [vol.In(CAN)],
        }
    },
    vol.Optional("setup_done"): cv.boolean,
    vol.Optional("auto"): {
        vol.Optional("leave"): cv.boolean,
        vol.Optional("back"): cv.boolean,
        vol.Optional("minutes"): vol.All(vol.Coerce(int), vol.Range(min=1, max=60)),
        vol.Optional("people"): [cv.entity_domain("person")],
    },
    vol.Optional("watch"): {vol.In(["battery", "offline", "lights", "open"]): cv.boolean},
}


DID = {"valve": "Tiyo dlo a fèmen poukont li.", "valve_failed": "Tiyo dlo a PA fèmen. Al fèmen l ak men w."}
KEPT = ("shots", "lit", "guests", "homes", "report_to", "seed", "outage", "brand_from")


class Manager:
    """Keeps the settings, the last mode and what the watcher found."""

    def __init__(self, hass: HomeAssistant, words: Words) -> None:
        self.hass, self.words = hass, words
        self.store: Store = Store(hass, 1, DOMAIN)
        self.config = deepcopy(DEFAULT_CONFIG)
        self.dismissed: list[str] = []
        self.known: set[str] = set()
        self.log: list[dict] = []
        self.problems: list[dict] = []
        self.mode: str | None = None
        self.mode_at: str | None = None
        self.checked: str | None = None
        self.started = False
        self.whatsapp: WhatsApp | None = None
        self.cloud: Cloud | None = None
        self.shots: list[dict] = []  # camera alerts, newest last
        self.lit: list[str] = []  # areas that vacation mode turned on
        self.guests: list[dict] = []
        self.homes: list[dict] = []  # homes this installer looks after
        self.report_to: str | None = None  # the installer's address: a secret
        self.reporter: HomeReporter | None = None
        self.over: dict[str, datetime] = {}
        self.seed = secrets.token_hex(8)
        self.outage: str | None = None  # when the mains failed, while it lasts
        self.brand_from: dict | None = None  # the installer's own brand, sent by their server
        self.journal = Journal(hass, self)
        self.power: Power | None = None
        self.auto_armed = False  # True only while an alarm this integration armed by itself is on

    @property
    def brand(self) -> dict:
        """The brand set in this home, else the one of the installer it is joined to."""
        own = self.config["brand"]
        return own if own["name"] or not self.brand_from else {**DEFAULT_CONFIG["brand"], **self.brand_from}

    async def load(self) -> None:
        await self.journal.load()
        stored = await self.store.async_load()
        data = stored or {}
        saved = data.get("config", {})
        if stored is None:  # a new home starts in the language chosen for Home Assistant
            spoken = (self.hass.config.language or "").split("-")[0]
            saved = {"lang": spoken if spoken in LANGS else "en"}
        self.config = {**deepcopy(DEFAULT_CONFIG), **saved, **{k: {**DEFAULT_CONFIG[k], **saved.get(k, {})} for k in GROUPS}}
        self.dismissed = data.get("dismissed", [])
        self.known = set(data.get("known", []))
        self.log = data.get("log", [])
        self.auto_armed = data.get("auto_armed", False)
        for key in KEPT:
            if key in data:
                setattr(self, key, data[key])

    def save(self) -> None:
        self.store.async_delay_save(
            lambda: {"config": self.config, "dismissed": self.dismissed, "known": sorted(self.known), "log": self.log, "auto_armed": self.auto_armed, **{k: getattr(self, k) for k in KEPT}}, 2
        )

    def t(self, text: str) -> str:
        """The text in the language of this home."""
        return self.words.tr(text, self.config["lang"])

    def changed(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL)
        self.save()

    def hungry(self) -> list[dict]:
        """Devices above the chosen power for longer than the chosen time."""
        conf, now, out, seen = self.config["energy"], dt_util.utcnow(), [], set()
        if conf["limit"]:
            for s in self.hass.states.async_all("sensor"):
                if s.attributes.get("device_class") != "power" or s.entity_id == self.config["power"]:
                    continue
                try:
                    watts = float(s.state) * {"kW": 1000, "MW": 1e6, "mW": 0.001}.get(s.attributes.get("unit_of_measurement"), 1)
                except ValueError:
                    continue
                if watts <= conf["limit"]:
                    continue
                seen.add(s.entity_id)
                if now - self.over.setdefault(s.entity_id, now) >= timedelta(minutes=conf["minutes"]):
                    name = s.attributes.get("friendly_name", s.entity_id)
                    text = f"{name} konsome plis pase {conf['limit']} W depi {conf['minutes']} minit."
                    out.append({"key": f"power:{s.entity_id}", "text": text, "level": "warn", "entity_id": s.entity_id, "action": None})
        self.over = {k: v for k, v in self.over.items() if k in seen}
        return out

    def set_mode(self, mode: str) -> None:
        self.mode, self.mode_at = mode, dt_util.utcnow().isoformat()
        async_dispatcher_send(self.hass, SIGNAL)

    def note(self, text: str) -> None:
        self.log = [*self.log, {"at": dt_util.utcnow().isoformat(), "text": text}][-30:]

    async def check(self, *_) -> None:
        """Look at the house and tell the chosen phones about anything new."""
        found = find_problems(self.hass, self.config, self.started) + self.hungry() + silent_homes(self)
        if self.config["vacation"]["on"]:  # those lights are on purpose
            found = [f for f in found if f["key"] != "lights"]
        if self.outage:  # plugs without mains cannot answer
            found = [f for f in found if not f["key"].startswith("offline:")]
        found.sort(key=lambda f: ("urgent", "warn", "info").index(f["level"]))
        keys = {f["key"] for f in found}
        # until devices had time to come up, a missing problem says nothing
        gone = {k for k in self.known if k not in keys} if self.started else set()
        fresh = [f for f in found if f["key"] not in self.known]
        self.known = (self.known - gone) | keys
        self.dismissed = [k for k in self.dismissed if k not in gone]
        self.problems = [f for f in found if f["key"] not in self.dismissed]
        self.checked = dt_util.utcnow().isoformat()
        for f in fresh:
            self.note(f["text"])
        async_dispatcher_send(self.hass, SIGNAL)
        self.save()
        for f in fresh:
            await self.notify(f["text"], f["level"] == "urgent", f["action"], everyone=f["key"].startswith("urgent:") and self.config["safety"]["all_phones"])

    async def notify(self, text: str, urgent: bool = False, action: str | None = None, *, image: str | None = None, tag: str | None = None, again: bool = True, everyone: bool = False, raw: bool = False) -> int:
        sent, names, text = 0, list(self.config["notify"]), text if raw else self.t(text)
        if everyone:
            names += [n for n in self.hass.services.async_services_for_domain("notify") if n.startswith("mobile_app_") and n not in names]
        for name in names:
            if not self.hass.services.has_service("notify", name):
                continue
            data = {"ttl": 0, "priority": "high", "channel": "Kay Premium ijan"} if urgent else {"channel": "Kay Premium"}
            data["url"] = data["clickAction"] = f"/{PANEL_URL}"
            if action == "lights_off":
                data["actions"] = [{"action": ACTION_LIGHTS, "title": self.t("Etenn yo")}]
            if image:
                data["image"] = image
            if tag:
                data["tag"] = tag
                data["alert_once"] = not again
            try:
                await self.hass.services.async_call("notify", name, {"title": "Kay Premium", "message": text, "data": data}, blocking=True)
                sent += 1
            except Exception as err:  # noqa: BLE001 - one phone must not stop the others
                _LOGGER.warning("Notification to %s failed: %s", name, type(err).__name__)
        return sent


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Serve the files and register what stays for the whole run."""
    await hass.http.async_register_static_paths([StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)])
    hass.http.register_view(GuestView(hass))
    hass.http.register_view(HomeView(hass))
    hass.http.register_view(ReportView(hass))
    for command in (ws_get, ws_save, ws_voice, ws_guest_add, ws_guest_remove, ws_home_add, ws_home_remove, ws_link, ws_try_camera, ws_journal, ws_users, ws_listen, ws_try_bell, ws_enable_power):
        websocket_api.async_register_command(hass, command)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if "webhook_id" not in entry.data:
        # an address and a password for Meta, made once and never shown in the panel
        hass.config_entries.async_update_entry(entry, data={**entry.data, "webhook_id": webhook.async_generate_id(), "verify_token": secrets.token_urlsafe(24)})
    manager = Manager(hass, await hass.async_add_executor_job(Words.load))
    await manager.load()
    entry.runtime_data = manager
    hass.data[DOMAIN] = manager

    async def run_mode(call: ServiceCall) -> dict:
        await require(hass, manager, call.context, "modes")
        mode = call.data["mode"]
        result = await ModeRunner(hass, manager.config, call.context).run(mode, call.data.get("code"))
        manager.set_mode(mode)
        return result

    async def dismiss(call: ServiceCall) -> None:
        manager.dismissed = [*manager.dismissed, call.data["key"]]
        manager.problems = [f for f in manager.problems if f["key"] != call.data["key"]]
        manager.save()
        async_dispatcher_send(hass, SIGNAL)

    async def check(call: ServiceCall) -> None:
        await manager.check()

    scheduler = Scheduler(hass, manager)
    assistant = Assistant(hass, manager)

    async def ask(call: ServiceCall) -> dict:
        await require(hass, manager, call.context, "ai")
        return await assistant.answer(call.data["text"], call.data.get("conversation_id"), call.context)


    async def run_routine(call: ServiceCall) -> dict:
        routine = next((r for r in manager.config["routines"] if r["id"] == call.data["id"]), None)
        if routine is None:
            raise ServiceValidationError("Unknown routine")
        return await scheduler.run(routine)

    async def report(call: ServiceCall) -> dict:
        return {"sent": await scheduler.report()}

    async def phone_action(event: Event) -> None:
        """The button on the "lights left on" notification."""
        on = [e for e in entity_areas(hass, "light") if hass.states.is_state(e, "on")]
        await ModeRunner(hass, manager.config, event.context).call("light", "turn_off", on)

    async def test_notify(call: ServiceCall) -> dict:
        return {"sent": await manager.notify("Tès: avètisman yo mache.")}

    hass.services.async_register(DOMAIN, "mode", run_mode, vol.Schema({vol.Required("mode"): vol.In(MODES), vol.Optional("code"): cv.string}), SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "dismiss", dismiss, vol.Schema({vol.Required("key"): cv.string}))
    hass.services.async_register(DOMAIN, "check", check, vol.Schema({}))
    hass.services.async_register(DOMAIN, "test_notify", test_notify, vol.Schema({}), SupportsResponse.OPTIONAL)

    hass.services.async_register(DOMAIN, "run_routine", run_routine, vol.Schema({vol.Required("id"): cv.string}), SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "report", report, vol.Schema({}), SupportsResponse.OPTIONAL)
    hass.services.async_register(
        DOMAIN,
        "ask",
        ask,
        vol.Schema({vol.Required("text"): vol.All(cv.string, vol.Length(min=1, max=1000)), vol.Optional("conversation_id"): vol.Any(None, cv.string)}),
        SupportsResponse.OPTIONAL,
    )
    if entry.options.get("phone_id"):
        manager.whatsapp = WhatsApp(hass, entry, manager, assistant)
        manager.whatsapp.start()
    if entry.options.get("cloud"):
        manager.cloud = Cloud(hass, entry.options["cloud"])
        entry.async_on_unload(manager.cloud.close)
    entry.async_on_unload(scheduler.start())
    entry.async_on_unload(
        hass.bus.async_listen("mobile_app_notification_action", phone_action, event_filter=callback(lambda data: data.get("action") == ACTION_LIGHTS))
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="kay-premium-panel",
        sidebar_title="Kay Premium",
        sidebar_icon="mdi:home-heart",
        module_url=f"{STATIC_URL}/app.js?v={VERSION}",
        embed_iframe=True,
        config={"version": VERSION},
    )

    @callback
    def urgent_filter(data: dict) -> bool:
        new, old = data["new_state"], data["old_state"]
        if new is None or (old is not None and old.state == new.state):
            return False
        # the end counts too: a detector that starts again a minute later must be told again
        states = {new.state, old.state if old else None}
        return (new.domain == "binary_sensor" and "on" in states and new.attributes.get("device_class") in URGENT) or (
            new.domain == "alarm_control_panel" and "triggered" in states
        )

    async def urgent(event: Event) -> None:
        new, old = event.data["new_state"], event.data["old_state"]
        # a detector that only comes back online with an old alarm is told, but moves nothing
        if new.domain == "binary_sensor" and new.state == "on" and old is not None and old.state == "off":
            for what in await react(hass, manager.config, new):
                if text := DID.get(what):
                    manager.note(text)
                    await manager.notify(text, urgent=True, everyone=manager.config["safety"]["all_phones"])
        await manager.check()

    auto = AutoArm(hass, manager)
    entry.async_on_unload(auto.start())
    entry.async_on_unload(Vision(hass, manager).start())
    entry.async_on_unload(Vacation(hass, manager).start())
    entry.async_on_unload(manager.journal.start())
    entry.async_on_unload(Bell(hass, manager).start())
    manager.power = Power(hass, manager)
    entry.async_on_unload(manager.power.start())
    manager.reporter = HomeReporter(hass, manager)
    entry.async_on_unload(manager.reporter.start())

    async def settled(_now) -> None:
        manager.started = True
        auto.evaluate()
        manager.power.evaluate()
        await manager.check()

    entry.async_on_unload(hass.bus.async_listen(EVENT_STATE_CHANGED, urgent, event_filter=urgent_filter))
    entry.async_on_unload(async_track_time_interval(hass, manager.check, CHECK_EVERY))
    entry.async_on_unload(async_call_later(hass, 180, settled))
    entry.async_on_unload(async_call_later(hass, 15, manager.check))
    if manager.cloud:
        tell_backup(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    frontend.async_remove_panel(hass, PANEL_URL)
    for name in ("mode", "dismiss", "check", "test_notify", "run_routine", "report", "ask"):
        hass.services.async_remove(DOMAIN, name)
    old = hass.data.pop(DOMAIN, None)
    if old and old.cloud:
        tell_backup(hass)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Give the first page back to Home Assistant, or everyone would land on a page that is gone."""
    try:
        from homeassistant.components.frontend.storage import async_system_store

        store = await async_system_store(hass)
    except ImportError:
        return
    core = store.data.get("core") or {}
    if core.get("default_panel") == PANEL_URL:
        await store.async_set_item("core", {**core, "default_panel": "lovelace"})


def _admin(hass: HomeAssistant, manager: Manager) -> dict:
    """What only an administrator sees. No key and no address of a link."""
    engine = engine_for(hass, manager.config)
    return {
        "guests": [{k: g[k] for k in ("id", "name", "until", "items")} for g in manager.guests if live(g)],
        "homes": [{k: v for k, v in h.items() if k != "hash"} for h in manager.homes],
        "link": {"on": bool(manager.report_to), "ok": manager.reporter.ok if manager.reporter else None},
        "cloud": {"name": c.name, "last": c.last, "count": c.count, "error": c.error} if (c := manager.cloud) else None,
        "stt": None if engine is None else language(engine, manager.config["lang"]) is not None,
        "power": {**find_power(hass), "mains": manager.power.mains() if manager.power else None, "level": manager.power.level() if manager.power else None},
        "outage": manager.outage,
    }


def _reply(hass: HomeAssistant, manager: Manager, connection) -> dict:
    kinds = {a.id: room_kind(a, manager.config) for a in ar.async_get(hass).async_list_areas()}
    now, runs = dt_util.utcnow(), {}
    for routine in manager.config["routines"]:
        moment = next_run(hass, routine, now)
        runs[routine["id"]] = moment.isoformat() if moment else None
    user, config = connection.user, manager.config
    if not user.is_admin:
        config = {k: v for k, v in config.items() if k != "profiles"}
    sees = lambda what: allowed(manager, user, what)  # noqa: E731
    return {"me": profile(manager, user), "brand": manager.brand, "config": config, "kinds": kinds, "runs": runs, "wa": {"numbers": len(wa.allowed), "error": wa.error} if (wa := manager.whatsapp) else None, "log": manager.log if sees("system") else [], "shots": manager.shots[-12:] if sees("cams") else [], "admin": _admin(hass, manager) if connection.user.is_admin else None, "version": VERSION}


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/get"})
@callback
def ws_get(hass, connection, msg) -> None:
    if manager := hass.data.get(DOMAIN):
        connection.send_result(msg["id"], _reply(hass, manager, connection))
    else:
        connection.send_error(msg["id"], "not_ready", "Kay Premium is not loaded")


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/save", vol.Required("config"): SAVE_SCHEMA})
@websocket_api.require_admin
@callback
def ws_save(hass, connection, msg) -> None:
    if not (manager := hass.data.get(DOMAIN)):
        connection.send_error(msg["id"], "not_ready", "Kay Premium is not loaded")
        return
    new = msg["config"]
    merged = {k: {**manager.config[k], **new[k]} for k in GROUPS if k in new}
    manager.config = {**manager.config, **new, **merged}
    manager.save()
    manager.power.evaluate()
    hass.async_create_task(manager.check())
    connection.send_result(msg["id"], _reply(hass, manager, connection))


def _found(items: list[dict], item_id: str) -> list[dict]:
    return [i for i in items if i["id"] != item_id]


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/voice", vol.Required("audio"): vol.All(cv.string, vol.Length(max=2_800_000))})
@websocket_api.async_response
async def ws_voice(hass, connection, msg) -> None:
    """Words from a recording made in the panel. The sound is not kept."""
    try:
        data = base64.b64decode(msg["audio"], validate=True)
    except binascii.Error:
        connection.send_error(msg["id"], "invalid_format", "Not base64")
        return
    text, state = await transcribe(hass, hass.data[DOMAIN].config, data)
    connection.send_result(msg["id"], {"text": text, "state": state})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/guest_add",
    vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=40)),
    vol.Required("hours"): vol.All(vol.Coerce(int), vol.Range(min=1, max=720)),
    vol.Required("items"): vol.All([cv.entity_domain(list(GUEST_DOMAINS))], vol.Length(min=1, max=30)),
})
@websocket_api.require_admin
@callback
def ws_guest_add(hass, connection, msg) -> None:
    manager = hass.data[DOMAIN]
    key, hashed = new_key()
    until = (dt_util.utcnow() + timedelta(hours=msg["hours"])).isoformat()
    guest = {"id": secrets.token_hex(4), "name": msg["name"], "until": until, "items": msg["items"], "hash": hashed}
    manager.guests = [*[g for g in manager.guests if live(g)], guest][-20:]
    manager.save()
    connection.send_result(msg["id"], {"path": f"/api/kay_premium/guest/{key}", **_reply(hass, manager, connection)})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/guest_remove", vol.Required("id_"): cv.string})
@websocket_api.require_admin
@callback
def ws_guest_remove(hass, connection, msg) -> None:
    manager = hass.data[DOMAIN]
    manager.guests = _found(manager.guests, msg["id_"])
    manager.save()
    connection.send_result(msg["id"], _reply(hass, manager, connection))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/home_add", vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=40))})
@websocket_api.require_admin
@callback
def ws_home_add(hass, connection, msg) -> None:
    manager = hass.data[DOMAIN]
    if len(manager.homes) >= 200:
        connection.send_error(msg["id"], "too_many", "Too many homes")
        return
    key, hashed = new_key()
    manager.homes = [*manager.homes, {"id": secrets.token_hex(4), "name": msg["name"], "hash": hashed, "at": None, "report": None}]
    manager.save()
    connection.send_result(msg["id"], {"path": HOME_PATH + key, **_reply(hass, manager, connection)})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/home_remove", vol.Required("id_"): cv.string})
@websocket_api.require_admin
@callback
def ws_home_remove(hass, connection, msg) -> None:
    manager = hass.data[DOMAIN]
    manager.homes = _found(manager.homes, msg["id_"])
    manager.save()
    connection.send_result(msg["id"], _reply(hass, manager, connection))


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/link",
    vol.Required("url"): vol.Any(None, vol.Match(r"^https?://[^\s/?#@]+/api/kay_premium/home/[A-Za-z0-9_-]{40,60}$")),
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_link(hass, connection, msg) -> None:
    """Join this home to its installer, or leave."""
    manager = hass.data[DOMAIN]
    manager.report_to = msg["url"]
    if msg["url"] and not await manager.reporter.send():
        manager.report_to = None
    elif not msg["url"]:
        manager.reporter.ok = None
        manager.brand_from = None
    manager.save()
    connection.send_result(msg["id"], _reply(hass, manager, connection))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/try_camera", vol.Required("camera"): cv.entity_domain("camera")})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_try_camera(hass, connection, msg) -> None:
    shot = await Vision(hass, hass.data[DOMAIN]).alert(msg["camera"])
    connection.send_result(msg["id"], shot)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/journal"})
@callback
def ws_journal(hass, connection, msg) -> None:
    manager = hass.data[DOMAIN]
    if not allowed(manager, connection.user, "journal"):
        connection.send_error(msg["id"], "unauthorized", "Not in this profile")
        return
    items = manager.journal.items
    if not allowed(manager, connection.user, "cams"):
        items = [{k: v for k, v in i.items() if k not in ("file", "said")} for i in items]
    connection.send_result(msg["id"], {"items": items})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/users"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_users(hass, connection, msg) -> None:
    users = [u for u in await hass.auth.async_get_users() if u.is_active and not u.system_generated]
    connection.send_result(msg["id"], [{"id": u.id, "name": u.name or "?", "admin": u.is_admin} for u in users])


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/listen"})
@callback
def ws_listen(hass, connection, msg) -> None:
    """Tells an open screen at once that someone rings."""

    @callback
    def rings(data: dict) -> None:
        if allowed(hass.data[DOMAIN], connection.user, "cams"):
            connection.send_message(websocket_api.event_message(msg["id"], data))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(hass, SIGNAL_BELL, rings)
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/try_bell", vol.Required("sensor"): cv.entity_domain(list(TRIGGERS)), vol.Required("camera"): vol.Any(None, cv.entity_domain("camera"))})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_try_bell(hass, connection, msg) -> None:
    connection.send_result(msg["id"], await Bell(hass, hass.data[DOMAIN]).ring({"sensor": msg["sensor"], "camera": msg["camera"]}))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/enable_power"})
@websocket_api.require_admin
@callback
def ws_enable_power(hass, connection, msg) -> None:
    """Turn on System Monitor's own battery detectors, which start disabled. Home Assistant loads them within a minute."""
    entities = er.async_get(hass)
    for entity_id in find_power(hass)["off"]:
        if entities.async_get(entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION:
            entities.async_update_entity(entity_id, disabled_by=None)
    connection.send_result(msg["id"], _reply(hass, hass.data[DOMAIN], connection))
