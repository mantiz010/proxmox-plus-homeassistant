from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfInformation, UnitOfTime
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import ProxmoxPlusCoordinator
from .entity import ProxmoxPlusEntity


@dataclass(frozen=True)
class ProxmoxPlusSensorDescription:
    key: str
    name: str
    value: Callable[[dict[str, Any]], Any]
    icon: str | None = None
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT


SUMMARY_SENSORS = (
    ProxmoxPlusSensorDescription("node_count", "Node Count", lambda d: d["summary"].get("node_count"), "mdi:server-network"),
    ProxmoxPlusSensorDescription("guest_count", "Guest Count", lambda d: d["summary"].get("guest_count"), "mdi:monitor-multiple"),
    ProxmoxPlusSensorDescription("running_guests", "Running Guests", lambda d: d["summary"].get("running_guests"), "mdi:play-circle"),
    ProxmoxPlusSensorDescription("stopped_guests", "Stopped Guests", lambda d: d["summary"].get("stopped_guests"), "mdi:stop-circle"),
    ProxmoxPlusSensorDescription("storage_count", "Storage Count", lambda d: d["summary"].get("storage_count"), "mdi:database"),
    ProxmoxPlusSensorDescription("failed_recent_tasks", "Failed Recent Tasks", lambda d: d["summary"].get("failed_recent_tasks"), "mdi:alert-circle"),
)

NODE_SENSORS = (
    ProxmoxPlusSensorDescription("cpu", "CPU Use", lambda n: _percent(n.get("cpu")), "mdi:cpu-64-bit", PERCENTAGE),
    ProxmoxPlusSensorDescription("memory_used", "Memory Used", lambda n: n.get("memory", {}).get("used"), "mdi:memory", UnitOfInformation.BYTES, SensorDeviceClass.DATA_SIZE),
    ProxmoxPlusSensorDescription("memory_total", "Memory Total", lambda n: n.get("memory", {}).get("total"), "mdi:memory", UnitOfInformation.BYTES, SensorDeviceClass.DATA_SIZE),
    ProxmoxPlusSensorDescription("rootfs_used", "Root Disk Used", lambda n: n.get("rootfs", {}).get("used"), "mdi:harddisk", UnitOfInformation.BYTES, SensorDeviceClass.DATA_SIZE),
    ProxmoxPlusSensorDescription("rootfs_total", "Root Disk Total", lambda n: n.get("rootfs", {}).get("total"), "mdi:harddisk", UnitOfInformation.BYTES, SensorDeviceClass.DATA_SIZE),
    ProxmoxPlusSensorDescription("uptime", "Uptime", lambda n: n.get("uptime"), "mdi:timer-outline", UnitOfTime.SECONDS, SensorDeviceClass.DURATION),
)

STORAGE_SENSORS = (
    ProxmoxPlusSensorDescription("used", "Used", lambda s: s.get("used"), "mdi:database", UnitOfInformation.BYTES, SensorDeviceClass.DATA_SIZE),
    ProxmoxPlusSensorDescription("total", "Total", lambda s: s.get("total"), "mdi:database", UnitOfInformation.BYTES, SensorDeviceClass.DATA_SIZE),
    ProxmoxPlusSensorDescription("used_percent", "Used Percent", lambda s: _storage_percent(s), "mdi:chart-donut", PERCENTAGE),
)


async def async_setup_entry(hass, entry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ProxmoxPlusCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [
        ProxmoxSummarySensor(coordinator, entry.entry_id, description)
        for description in SUMMARY_SENSORS
    ]

    for node in (coordinator.data or {}).get("nodes", []):
        node_name = str(node.get("node") or "")
        if not node_name:
            continue
        for description in NODE_SENSORS:
            entities.append(ProxmoxNodeSensor(coordinator, entry.entry_id, node_name, description))

    for storage in (coordinator.data or {}).get("storage", []):
        node_name = str(storage.get("node") or "")
        storage_name = str(storage.get("storage") or "")
        if not node_name or not storage_name:
            continue
        for description in STORAGE_SENSORS:
            entities.append(ProxmoxStorageSensor(coordinator, entry.entry_id, node_name, storage_name, description))

    async_add_entities(entities)


class ProxmoxSummarySensor(ProxmoxPlusEntity, SensorEntity):
    def __init__(self, coordinator: ProxmoxPlusCoordinator, entry_id: str, description: ProxmoxPlusSensorDescription) -> None:
        super().__init__(coordinator, entry_id, f"summary_{description.key}")
        self.description = description
        self._attr_name = description.name
        self._attr_icon = description.icon
        self._attr_native_unit_of_measurement = description.unit
        self._attr_device_class = description.device_class
        self._attr_state_class = description.state_class

    @property
    def native_value(self) -> Any:
        return self.description.value(self.coordinator.data or {"summary": {}})


class ProxmoxNodeSensor(ProxmoxPlusEntity, SensorEntity):
    def __init__(
        self,
        coordinator: ProxmoxPlusCoordinator,
        entry_id: str,
        node_name: str,
        description: ProxmoxPlusSensorDescription,
    ) -> None:
        super().__init__(coordinator, entry_id, f"node_{node_name}_{description.key}")
        self.node_name = node_name
        self.description = description
        self._attr_name = f"{node_name} {description.name}"
        self._attr_icon = description.icon
        self._attr_native_unit_of_measurement = description.unit
        self._attr_device_class = description.device_class
        self._attr_state_class = description.state_class

    @property
    def native_value(self) -> Any:
        node = _find_node(self.coordinator.data or {}, self.node_name)
        if node is None:
            return None
        return self.description.value(node)


class ProxmoxStorageSensor(ProxmoxPlusEntity, SensorEntity):
    def __init__(
        self,
        coordinator: ProxmoxPlusCoordinator,
        entry_id: str,
        node_name: str,
        storage_name: str,
        description: ProxmoxPlusSensorDescription,
    ) -> None:
        super().__init__(coordinator, entry_id, f"storage_{node_name}_{storage_name}_{description.key}")
        self.node_name = node_name
        self.storage_name = storage_name
        self.description = description
        self._attr_name = f"{node_name} {storage_name} {description.name}"
        self._attr_icon = description.icon
        self._attr_native_unit_of_measurement = description.unit
        self._attr_device_class = description.device_class
        self._attr_state_class = description.state_class

    @property
    def native_value(self) -> Any:
        storage = _find_storage(self.coordinator.data or {}, self.node_name, self.storage_name)
        if storage is None:
            return None
        return self.description.value(storage)


def _find_node(data: dict[str, Any], node_name: str) -> dict[str, Any] | None:
    for node in data.get("nodes", []):
        if str(node.get("node") or "") == node_name:
            return node
    return None


def _find_storage(data: dict[str, Any], node_name: str, storage_name: str) -> dict[str, Any] | None:
    for storage in data.get("storage", []):
        if str(storage.get("node") or "") == node_name and str(storage.get("storage") or "") == storage_name:
            return storage
    return None


def _percent(value: Any) -> float | None:
    if value is None:
        return None
    return round(float(value) * 100, 2)


def _storage_percent(storage: dict[str, Any]) -> float | None:
    total = storage.get("total")
    used = storage.get("used")
    if not total:
        return None
    return round(float(used or 0) / float(total) * 100, 2)
