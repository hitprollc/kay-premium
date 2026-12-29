"""Adding Kay Premium takes one confirmation. The options hold the WhatsApp and cloud accounts, which must never reach the panel."""

import re

try:
    import probatio as vol
except ImportError:  # Home Assistant before the switch to probatio
    import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.util import slugify

from .cloud import Cloud, good_address
from .const import DOMAIN
from .whatsapp import callback_url, check_account, numbers

SECRET = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class KayPremiumFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="Kay Premium", data={})
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return Accounts()


class Accounts(OptionsFlowWithReload):
    async def async_step_init(self, user_input: dict | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="init", menu_options=["whatsapp", "cloud"])

    async def async_step_cloud(self, user_input: dict | None = None) -> ConfigFlowResult:
        options, errors = dict(self.config_entry.options), {}
        old = options.pop("cloud", {})
        if user_input is not None:
            endpoint = user_input.get("endpoint", "").strip().rstrip("/")
            if not endpoint:
                return self.async_create_entry(data=options)
            new = {
                "endpoint": endpoint if "://" in endpoint else "https://" + endpoint,
                "bucket": user_input.get("bucket", "").strip(),
                "key": user_input.get("key", "").strip(),
                # an empty secret field keeps the one already saved
                "secret": user_input.get("secret", "").strip() or old.get("secret", ""),
                # each home gets its own folder, so that several homes can share one bucket
                "folder": user_input.get("folder", "").strip().strip("/") or "kay-premium",
            }
            for key in ("bucket", "key", "secret"):
                if not new[key]:
                    errors[key] = "required"
            if not good_address(new["endpoint"]):
                errors["endpoint"] = "bad_address"
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", new["folder"]):
                errors["folder"] = "bad_folder"
            if not errors:
                cloud = Cloud(self.hass, new)
                try:
                    if found := await cloud.check():
                        errors["base"] = found
                finally:
                    await cloud.close()
            if not errors:
                return self.async_create_entry(data={**options, "cloud": new})
        shown = user_input or old or {"endpoint": "https://s3.us-east-1.strg.net", "folder": slugify(self.hass.config.location_name)[:60] or "kay-premium"}
        fields = {vol.Optional(k, description={"suggested_value": shown.get(k, "")}): str for k in ("endpoint", "bucket", "key")}
        schema = vol.Schema({**fields, vol.Optional("secret"): SECRET, vol.Optional("folder", description={"suggested_value": shown.get("folder", "")}): str})
        return self.async_show_form(step_id="cloud", data_schema=schema, errors=errors)

    async def async_step_whatsapp(self, user_input: dict | None = None) -> ConfigFlowResult:
        old, errors = self.config_entry.options, {}
        kept = {"cloud": old["cloud"]} if "cloud" in old else {}
        if user_input is not None:
            phone_id = user_input.get("phone_id", "").strip()
            if not phone_id:
                return self.async_create_entry(data=kept)
            new = {
                "phone_id": phone_id,
                # an empty secret field keeps the one already saved
                "token": user_input.get("token", "").strip() or old.get("token", ""),
                "secret": user_input.get("secret", "").strip() or old.get("secret", ""),
                "numbers": numbers(user_input.get("numbers", "")),
            }
            if not phone_id.isdigit():
                errors["phone_id"] = "bad_id"
            for key in ("token", "secret"):
                if not new[key]:
                    errors[key] = "required"
            if not new["numbers"] or any(not 8 <= len(n) <= 15 for n in new["numbers"]):
                errors["numbers"] = "bad_number"
            if not errors and (problem := await check_account(self.hass, phone_id, new["token"])):
                errors["base"] = problem
            if not errors:
                return self.async_create_entry(data={**new, **kept})
        shown = user_input or {"phone_id": old.get("phone_id", ""), "numbers": ", ".join("+" + n for n in old.get("numbers", []))}
        url = await callback_url(self.hass, self.config_entry.data["webhook_id"])
        schema = vol.Schema({
            vol.Optional("phone_id", description={"suggested_value": shown.get("phone_id", "")}): str,
            vol.Optional("token"): SECRET,
            vol.Optional("secret"): SECRET,
            vol.Optional("numbers", description={"suggested_value": shown.get("numbers", "")}): str,
        })
        return self.async_show_form(
            step_id="whatsapp", data_schema=schema, errors=errors, description_placeholders={"url": url or "-", "verify": self.config_entry.data["verify_token"]}
        )
