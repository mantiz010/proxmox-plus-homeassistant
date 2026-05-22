from __future__ import annotations

from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ProxmoxPlusClient, ProxmoxPlusError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN, LOGGER


class ProxmoxPlusCoordinator(DataUpdateCoordinator[dict]):
    def __init__(self, hass: HomeAssistant, client: ProxmoxPlusClient, host: str) -> None:
        super().__init__(
            hass,
            LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.client = client
        self.host = host

    async def _async_update_data(self) -> dict:
        try:
            return await self.client.snapshot()
        except ProxmoxPlusError as err:
            raise UpdateFailed(str(err)) from err
