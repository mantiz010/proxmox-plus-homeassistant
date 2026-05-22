from __future__ import annotations

from logging import getLogger

DOMAIN = "proxmox_plus"
LOGGER = getLogger(__package__)

CONF_HOST = "host"
CONF_PORT = "port"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_VERIFY_SSL = "verify_ssl"

DEFAULT_PORT = 8006
DEFAULT_VERIFY_SSL = False
DEFAULT_SCAN_INTERVAL = 30

