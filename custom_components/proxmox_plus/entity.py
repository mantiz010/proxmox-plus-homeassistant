from __future__ import annotations

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ProxmoxPlusCoordinator


class ProxmoxPlusEntity(CoordinatorEntity[ProxmoxPlusCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: ProxmoxPlusCoordinator, entry_id: str, key: str) -> None:
        super().__init__(coordinator)
        self._entry_id = entry_id
        self._key = key
        self._attr_unique_id = f"{entry_id}_{key}"

    @property
    def device_info(self) -> dict:
        host = self.coordinator.host
        return {
            "identifiers": {(DOMAIN, self._entry_id)},
            "name": f"Proxmox Plus {host}",
            "manufacturer": "Proxmox",
            "model": "Proxmox VE",
            "configuration_url": f"https://{host}:8006",
        }
