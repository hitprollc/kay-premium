"""Links that work without an account: a small guest page, and reports between a home and its installer.

A link holds a long random key. Only its hash is stored, so a link is shown once and cannot be read back.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
import hashlib
from html import escape
import hmac
import json
import logging
import secrets
from typing import TYPE_CHECKING

from aiohttp import ClientError, ClientTimeout
from aiohttp.web import Request, Response

from homeassistant.components.http import HomeAssistantView
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import DOMAIN, VERSION
from .logic import ModeRunner

if TYPE_CHECKING:
    from . import Manager

_LOGGER = logging.getLogger(__name__)
GUEST_DOMAINS = ("light", "switch", "fan")  # never a lock, a garage door or an alarm
EVERY = timedelta(minutes=15)
SILENT = timedelta(hours=1)
HOME_PATH = "/api/kay_premium/home/"
PRIVATE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"}


def new_key() -> tuple[str, str]:
    key = secrets.token_urlsafe(32)
    return key, digest(key)


def digest(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def find(items: list[dict], key: str) -> dict | None:
    wanted = digest(key)
    return next((i for i in items if hmac.compare_digest(i["hash"], wanted)), None)


def live(guest: dict) -> bool:
    until = dt_util.parse_datetime(guest["until"])
    return until is not None and until > dt_util.utcnow()


class GuestView(HomeAssistantView):
    url = "/api/kay_premium/guest/{key}"
    name = "api:kay_premium:guest"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    def guest(self, key: str) -> tuple[Manager | None, dict | None]:
        manager = self.hass.data.get(DOMAIN)
        guest = find(manager.guests, key) if manager else None
        return manager, guest if guest and live(guest) else None

    def states(self, guest: dict) -> list[dict]:
        out = []
        for entity_id in guest["items"]:
            if (state := self.hass.states.get(entity_id)) and state.domain in GUEST_DOMAINS:
                out.append({"id": entity_id, "name": state.attributes.get("friendly_name", entity_id), "on": state.state == "on", "dead": state.state == "unavailable"})
        return out

    async def get(self, request: Request, key: str) -> Response:
        manager, guest = self.guest(key)
        t = (lambda s: manager.t(s)) if manager else (lambda s: s)
        if guest is None:
            return Response(text=_page(t("Lyen sa a fini."), "", t("Mande mèt kay la yon nouvo lyen."), "", manager.config["lang"] if manager else "ht"), content_type="text/html", status=404, headers=PRIVATE)
        if "state" in request.query:
            return self.json(self.states(guest), headers=PRIVATE)
        nonce = secrets.token_urlsafe(12)
        until = dt_util.as_local(dt_util.parse_datetime(guest["until"])).strftime("%d/%m %H:%M")
        html = _page(self.hass.config.location_name, nonce, t(f"Lyen sa a mache jiska {until}."), t("Aparèy la pa reponn. Eseye ankò."), manager.config["lang"])
        policy = f"default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
        return Response(text=html, content_type="text/html", headers={**PRIVATE, "Content-Security-Policy": policy})

    async def post(self, request: Request, key: str) -> Response:
        manager, guest = self.guest(key)
        if guest is None:
            return self.json_message("expired", 404)
        try:
            data = await request.json()
            entity_id, on = data["id"], data["on"]
        except (ValueError, KeyError, TypeError):
            return self.json_message("bad request", 400)
        if entity_id not in guest["items"] or not isinstance(on, bool) or entity_id.split(".")[0] not in GUEST_DOMAINS:
            return self.json_message("not allowed", 403)
        runner = ModeRunner(self.hass, manager.config, Context())
        await runner.call(entity_id.split(".")[0], "turn_on" if on else "turn_off", [entity_id])
        return self.json(self.states(guest), status_code=502 if runner.failed else 200, headers=PRIVATE)


def _page(title: str, nonce: str, note: str, failed: str, lang: str) -> str:
    script = "" if not nonce else f"""<script nonce="{nonce}">
const box=document.querySelector('main'),err=document.querySelector('#e'),FAIL={json.dumps(failed).replace("<", chr(92) + "u003c")};
const draw=L=>{{box.replaceChildren(...L.map(x=>{{const b=document.createElement('button');b.type='button';b.disabled=x.dead;b.setAttribute('aria-pressed',x.on);b.append(x.name);b.onclick=()=>send(x);return b}}))}};
const run=async(u,o)=>{{try{{const r=await fetch(u,o);if(r.status===404)return location.reload();if(!r.ok)throw 0;draw(await r.json());err.textContent=''}}catch{{err.textContent=FAIL}}}};
const send=x=>run(location.pathname,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{id:x.id,on:!x.on}})}});
const load=()=>document.hidden||run(location.pathname+'?state');load();setInterval(load,5000);
</script>"""
    return f"""<!DOCTYPE html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title>
<style>body{{margin:0;min-height:100vh;background:#14110d;color:#f4ead9;font:17px/1.45 system-ui,sans-serif;padding:32px 18px;box-sizing:border-box}}h1{{font-size:30px;margin:0 0 6px}}p{{color:#bfb09a;margin:0 0 22px}}main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px;max-width:720px}}button{{font:inherit;color:inherit;text-align:start;min-height:92px;padding:16px;border:1px solid #3a3126;border-radius:20px;background:#221c15;cursor:pointer;overflow-wrap:anywhere}}button[aria-pressed=true]{{background:#ecc98a;color:#241a0c}}button:disabled{{opacity:.45}}button:focus-visible{{outline:3px solid #fff}}#e{{color:#ffb4a0;margin-top:18px}}</style>
<h1>{escape(title)}</h1><p>{escape(note)}</p><main></main><p id="e" role="status"></p>{script}</html>"""


class HomeView(HomeAssistantView):
    """The installer's side: homes send their technical state here."""

    url = HOME_PATH + "{key}"
    name = "api:kay_premium:home"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def post(self, request: Request, key: str) -> Response:
        manager = self.hass.data.get(DOMAIN)
        home = find(manager.homes, key) if manager else None
        if home is None:
            return self.json_message("unknown", 404)
        if (request.content_length or 0) > 20_000:
            return self.json_message("too large", 413)
        try:
            data = json.loads(await request.read())
            report = {
                "version": str(data["version"])[:20],
                "ha": str(data["ha"])[:20],
                "updates": max(0, min(999, int(data["updates"]))),
                "problems": [str(p)[:160] for p in data["problems"][:20]],
            }
        except (ValueError, KeyError, TypeError):
            return self.json_message("bad request", 400)
        home["report"], home["at"] = report, dt_util.utcnow().isoformat()
        manager.changed()
        return self.json({"ok": True, "brand": manager.config["brand"] if manager.config["brand"]["name"] else None})


def silent_homes(manager: Manager) -> list[dict]:
    """Homes that used to report and stopped."""
    now, out = dt_util.utcnow(), []
    for home in manager.homes:
        at = dt_util.parse_datetime(home["at"]) if home.get("at") else None
        if at and now - at > SILENT:
            out.append({"key": f"home:{home['id']}", "text": f"Kay {home['name']} pa voye nouvèl ankò.", "level": "warn", "entity_id": None, "action": None})
    return out


class HomeReporter:
    """The customer's side. Sends technical facts only: never who is home, an open door or a camera."""

    def __init__(self, hass: HomeAssistant, manager: Manager) -> None:
        self.hass, self.manager = hass, manager
        self.ok: bool | None = None

    def start(self) -> Callable[[], None]:
        return async_track_time_interval(self.hass, self.send, EVERY)

    async def send(self, *_) -> bool:
        if not (url := self.manager.report_to):
            self.ok = None
            return False
        body = {
            "version": VERSION,
            "ha": HA_VERSION,
            "updates": sum(s.state == "on" for s in self.hass.states.async_all("update")),
            "problems": [p["text"] for p in self.manager.problems if p["key"].startswith(("battery:", "offline:"))][:20],
        }
        try:
            async with async_get_clientsession(self.hass).post(url, json=body, timeout=ClientTimeout(total=15), allow_redirects=False) as answer:
                self.ok = answer.status == 200
                if self.ok:
                    await self.take_brand(answer)
        except (ClientError, TimeoutError, ValueError):
            self.ok = False
        if not self.ok:
            _LOGGER.warning("The installer's server did not take the report")
        return self.ok

    async def take_brand(self, answer) -> None:
        """The installer sets the logo once, on their own server. An answer that does not fit is ignored."""
        from . import BRAND_SCHEMA, vol  # noqa: PLC0415

        raw = b""
        async for part in answer.content.iter_chunked(65536):
            raw += part
            if len(raw) > 300_000:
                return
        try:
            brand = json.loads(raw).get("brand")
            brand = vol.Schema(BRAND_SCHEMA)(brand) if brand else None
        except (ValueError, AttributeError, vol.Invalid):
            return
        if brand != self.manager.brand_from:
            self.manager.brand_from = brand
            self.manager.changed()
