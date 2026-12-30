"""Provider-neutral LAN identity resolution. Hardware addresses stay in memory."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol

from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from .const import SOURCE_HOME_ASSISTANT
from .memgraph_client import MemgraphClient


class Provider(Protocol):
    domain: str

    def accepts(self, device: DeviceEntry) -> bool: ...

    def observations(self, hass: HomeAssistant, clients: list[DeviceEntry]) -> dict[str, str]:
        """Map registry IDs to observed addresses. Omit unavailable clients."""
        ...


class EeroProvider:
    domain = "eero"

    def accepts(self, device):
        return device.model in ("Client (Wired)", "Client (Wireless)", "Client") and any(
            domain == self.domain for domain, _ in device.identifiers
        )

    def observations(self, hass, clients):
        sources = defaultdict(list)
        for key in {k for d in clients for k in d.config_entries}:
            entry = hass.config_entries.async_get_entry(key)
            account = getattr(getattr(entry, "runtime_data", None), "account", None)
            for network in getattr(account, "networks", ()):
                for resource in getattr(network, "clients", ()):
                    sources[key, resource.known_id].append(resource.mac)
        result = {}
        for device in clients:
            values = [
                v
                for key in device.config_entries
                for domain, uid in device.identifiers
                if domain == self.domain
                for v in sources[key, uid]
            ]
            if len(values) == 1 and values[0]:
                result[device.id] = values[0]
        return result


PROVIDERS: tuple[Provider, ...] = (EeroProvider(),)


@dataclass(frozen=True)
class Interface:
    provider: str
    status: str
    owner: str | None = None


def normalize_mac(value: str | None) -> str | None:
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:[0-9a-f]{12}|[0-9a-f]{2}([:-])[0-9a-f]{2}(?:\1[0-9a-f]{2}){4})", value, re.I
    ):
        return None
    key = value.lower().replace(":", "").replace("-", "")
    return key if int(key, 16) and not int(key[:2], 16) & 1 else None


def is_interface(device: DeviceEntry | None) -> bool:
    return device is not None and any(p.accepts(device) for p in PROVIDERS)


def build_inventory(
    hass: HomeAssistant, devices: Iterable[DeviceEntry], providers: Sequence[Provider] = PROVIDERS
) -> dict[str, Interface]:
    owners = defaultdict(set)
    groups = defaultdict(list)
    for device in devices:
        for provider in providers:
            if provider.accepts(device):
                groups[provider.domain].append(device)
                break
        else:
            for kind, value in getattr(device, "connections", ()):
                if kind == "mac" and (key := normalize_mac(value)):
                    owners[key].add(device.id)
    inventory = {}
    for provider in providers:
        clients = groups[provider.domain]
        if not clients:
            continue
        observations = provider.observations(hass, clients)
        for device in clients:
            mac = normalize_mac(observations.get(device.id))
            matches = owners.get(mac, set())
            if mac is None:
                status = "unavailable"
            elif not matches:
                status = "unmatched"
            elif len(matches) > 1:
                status = "ambiguous"
            else:
                status = "matched"
            inventory[device.id] = Interface(
                provider.domain, status, next(iter(matches)) if len(matches) == 1 else None
            )
    return inventory


def display_name(device: DeviceEntry) -> str:
    """Avoid copying common MAC/IP fallback names into new interface metadata."""
    name = device.name_by_user or device.name or "Network interface"
    if (
        re.search(
            r"(?i)(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}|[0-9a-f]{12}|(?:\d{1,3}\.){3}\d{1,3}", name
        )
        or name.count(":") >= 2
    ):
        return "Network interface"
    return name


async def sync_interface(client: MemgraphClient, device: DeviceEntry, item: Interface):
    """Refresh generated ownership only. Missing observations preserve existing links."""
    await client.run_query_with_retry(
        "MERGE (i:NetworkInterface {ha_id: $id}) "
        "SET i.source = $source, i.integration = $provider, i.resolution = $status, "
        "i.model = $model, i.name = $name "
        "WITH i OPTIONAL MATCH (old:Device)-[r:HAS_INTERFACE]->(i) "
        "WHERE r.source = $source AND $status <> 'unavailable' "
        "AND ($owner IS NULL OR old.ha_id <> $owner) "
        "DELETE r WITH DISTINCT i MATCH (d:Device {ha_id: $owner}) "
        "WHERE NOT (:Device)-[:HAS_INTERFACE]->(i) "
        "MERGE (d)-[link:HAS_INTERFACE]->(i) ON CREATE SET link.source = $source",
        {
            "id": device.id,
            "provider": item.provider,
            "source": SOURCE_HOME_ASSISTANT,
            "status": item.status,
            "owner": item.owner,
            "model": device.model,
            "name": display_name(device),
        },
    )
