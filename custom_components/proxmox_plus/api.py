from __future__ import annotations

import ssl
from dataclasses import dataclass
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout


class ProxmoxPlusError(Exception):
    """Raised when the Proxmox API cannot be read."""


@dataclass(frozen=True)
class ProxmoxPlusConfig:
    host: str
    username: str
    password: str
    port: int = 8006
    verify_ssl: bool = False


class ProxmoxPlusClient:
    def __init__(self, session: ClientSession, config: ProxmoxPlusConfig) -> None:
        self._session = session
        self._config = config
        self._ticket: str | None = None
        self._csrf: str | None = None

    async def snapshot(self) -> dict[str, Any]:
        await self._login()
        nodes = await self._get("nodes")
        resources = await self._get("cluster/resources")

        node_items: list[dict[str, Any]] = []
        storage_items: list[dict[str, Any]] = []
        task_items: list[dict[str, Any]] = []

        for node in nodes:
            node_name = str(node.get("node") or "")
            if not node_name:
                continue
            status = await self._get(f"nodes/{node_name}/status")
            storage_rows = await self._get(f"nodes/{node_name}/storage")
            tasks = await self._get(f"nodes/{node_name}/tasks?limit=10")
            node_items.append(_merge(node, status, {"node": node_name}))
            for storage in storage_rows:
                storage_items.append(_merge(storage, {"node": node_name}))
            for task in tasks:
                task_items.append(_merge(task, {"node": node_name}))

        return {
            "nodes": node_items,
            "resources": resources,
            "storage": storage_items,
            "tasks": task_items,
            "summary": _summary(node_items, resources, storage_items, task_items),
        }

    async def _login(self) -> None:
        payload = {
            "username": self._config.username,
            "password": self._config.password,
        }
        data = await self._request("POST", "access/ticket", data=payload, auth=False)
        self._ticket = data.get("ticket")
        self._csrf = data.get("CSRFPreventionToken")
        if not self._ticket:
            raise ProxmoxPlusError("Proxmox login did not return a ticket")

    async def _get(self, path: str) -> Any:
        return await self._request("GET", path, auth=True)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        data: dict[str, Any] | None = None,
        auth: bool,
    ) -> Any:
        url = f"https://{self._config.host}:{self._config.port}/api2/json/{path}"
        headers: dict[str, str] = {}
        if auth:
            if not self._ticket:
                raise ProxmoxPlusError("Proxmox client is not logged in")
            headers["Cookie"] = f"PVEAuthCookie={self._ticket}"
            if self._csrf:
                headers["CSRFPreventionToken"] = self._csrf

        ssl_context: bool | ssl.SSLContext = self._config.verify_ssl
        try:
            async with self._session.request(
                method,
                url,
                data=data,
                headers=headers,
                ssl=ssl_context,
                timeout=ClientTimeout(total=20),
            ) as response:
                body = await response.json(content_type=None)
                if response.status >= 400:
                    raise ProxmoxPlusError(f"Proxmox API {path} failed: HTTP {response.status}")
        except (ClientError, TimeoutError, ValueError) as err:
            raise ProxmoxPlusError(f"Proxmox API {path} failed: {err}") from err

        if "data" not in body:
            raise ProxmoxPlusError(f"Proxmox API {path} returned no data")
        return body["data"]


def _merge(*items: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for item in items:
        result.update(item)
    return result


def _summary(
    nodes: list[dict[str, Any]],
    resources: list[dict[str, Any]],
    storage: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
) -> dict[str, Any]:
    guests = [r for r in resources if r.get("type") in ("qemu", "lxc")]
    running = [r for r in guests if r.get("status") == "running"]
    stopped = [r for r in guests if r.get("status") == "stopped"]
    failed_tasks = [
        t for t in tasks if str(t.get("status") or "").upper() == "STOPPED" and str(t.get("exitstatus") or "OK") != "OK"
    ]
    return {
        "node_count": len(nodes),
        "guest_count": len(guests),
        "running_guests": len(running),
        "stopped_guests": len(stopped),
        "storage_count": len(storage),
        "failed_recent_tasks": len(failed_tasks),
    }
