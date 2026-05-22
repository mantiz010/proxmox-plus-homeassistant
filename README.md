# Proxmox Plus for Home Assistant

Read-only Proxmox VE monitoring for a homelab Home Assistant dashboard.

## Sensors

- API online
- Node online
- Node CPU use
- Node memory used / total
- Node root disk used / total
- Node uptime
- Guest count
- Running guest count
- Stopped guest count
- Storage count
- Storage used / total / used percent
- Failed recent task count

## Setup

1. Copy `custom_components/proxmox_plus` into `/homeassistant/custom_components/`.
2. Restart Home Assistant.
3. Add integration: **Settings > Devices & services > Add Integration > Proxmox Plus**.
4. Enter the Proxmox host, username, password, port, and SSL setting.

Default host is `172.168.1.204` and default port is `8006`.

