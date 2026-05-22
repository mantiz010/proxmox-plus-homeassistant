from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ProxmoxPlusClient, ProxmoxPlusConfig, ProxmoxPlusError
from .const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DEFAULT_PORT,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
)


class ProxmoxPlusConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}

        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_HOST])
            self._abort_if_unique_id_configured()

            client = ProxmoxPlusClient(
                async_get_clientsession(self.hass),
                ProxmoxPlusConfig(
                    host=user_input[CONF_HOST],
                    username=user_input[CONF_USERNAME],
                    password=user_input[CONF_PASSWORD],
                    port=user_input[CONF_PORT],
                    verify_ssl=user_input[CONF_VERIFY_SSL],
                ),
            )
            try:
                snapshot = await client.snapshot()
            except ProxmoxPlusError:
                errors["base"] = "cannot_connect"
            else:
                nodes = snapshot.get("nodes") or []
                title = nodes[0].get("node") if nodes else user_input[CONF_HOST]
                return self.async_create_entry(title=f"Proxmox Plus {title}", data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default="172.168.1.204"): str,
                    vol.Required(CONF_USERNAME, default="root@pam"): str,
                    vol.Required(CONF_PASSWORD): str,
                    vol.Optional(CONF_PORT, default=DEFAULT_PORT): int,
                    vol.Optional(CONF_VERIFY_SSL, default=DEFAULT_VERIFY_SSL): bool,
                }
            ),
            errors=errors,
        )

