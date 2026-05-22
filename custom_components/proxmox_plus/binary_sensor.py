from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import ProxmoxPlusCoordinator
from .entity import ProxmoxPlusEntity


async def async_setup_entry(hass, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ProxmoxPlusCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [ProxmoxApiOnlineSensor(coordinator, entry.entry_id)]
    for node in (coordinator.data or {}).get("nodes", []):
        node_name = str(node.get("node") or "")
        if node_name:
            entities.append(ProxmoxNodeOnlineSensor(coordinator, entry.entry_id, node_name))
    async_add_entities(entities)


class ProxmoxApiOnlineSensor(ProxmoxPlusEntity, BinarySensorEntity):
    _attr_name = "API Online"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: ProxmoxPlusCoordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id, "api_online")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.last_update_success)


class ProxmoxNodeOnlineSensor(ProxmoxPlusEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: ProxmoxPlusCoordinator, entry_id: str, node_name: str) -> None:
        super().__init__(coordinator, entry_id, f"node_{node_name}_online")
        self.node_name = node_name
        self._attr_name = f"{node_name} Online"

    @property
    def is_on(self) -> bool:
        for node in (self.coordinator.data or {}).get("nodes", []):
            if str(node.get("node") or "") == self.node_name:
                return str(node.get("status") or "").lower() == "online"
        return False

