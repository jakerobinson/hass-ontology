"""Network identity contract with synthetic addresses only."""

from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock

import pytest

from custom_components.ontology.network_identity import (
    EeroProvider,
    build_inventory,
    display_name,
    normalize_mac,
    sync_interface,
)

MAC = "02:00:00:AA:BB:01"


def device(key, address=MAC):
    return Obj(
        id=key,
        name=key,
        name_by_user=None,
        model="host",
        connections={("mac", address)},
        identifiers=set(),
        config_entries=[],
    )


class FakeProvider:
    domain = "example"

    def accepts(self, device):
        return device.id == "client"

    def observations(self, hass, clients):
        return {"client": "020000aabb01"}


@pytest.mark.parametrize(
    "address",
    [
        None,
        "",
        "000000000000",
        "ff:ff:ff:ff:ff:ff",
        "01:00:00:00:00:00",
        "02:000000aabb01",
        "not-a-mac",
    ],
)
def test_invalid_addresses(address):
    assert normalize_mac(address) is None


def test_independent_provider_and_ambiguity():
    devices = [device("client")]

    def resolve():
        return build_inventory(None, devices, [FakeProvider()])["client"]

    assert resolve().status == "unmatched"
    devices.append(device("host", MAC.lower().replace(":", "-")))
    assert resolve().owner == "host"
    devices.append(device("other"))
    assert resolve().status == "ambiguous"
    assert resolve().owner is None


def test_eero_offline_and_unloaded():
    client = device("client")
    client.model = "Client (Wireless)"
    client.identifiers = {("eero", "42")}
    client.config_entries = ["entry"]
    account = Obj(networks=[Obj(clients=[Obj(known_id="42", mac=MAC, connected=False)])])
    entry = Obj(runtime_data=Obj(account=account))
    hass = Obj(config_entries=Obj(async_get_entry=lambda key: entry))

    def resolve():
        return build_inventory(hass, [client, device("host")], [EeroProvider()])["client"]

    assert resolve().owner == "host"
    entry.runtime_data = None
    assert resolve().status == "unavailable"


async def test_repeat_sync_and_owner_change():
    graph = AsyncMock()
    client = device("client")
    devices = [client, device("host")]

    async def sync():
        item = build_inventory(None, devices, [FakeProvider()])["client"]
        await sync_interface(graph, client, item)

    await sync()
    await sync()
    writes = graph.run_query_with_retry.await_args_list
    assert writes[0].args == writes[1].args
    query, params = writes[0].args
    assert "MERGE" in query and "r.source = $source" in query
    assert params["owner"] == "host"
    assert MAC.lower() not in str(params).lower()
    devices.pop()
    await sync()
    assert writes[-1].args[1]["owner"] is None


@pytest.mark.parametrize("name", [MAC, "unknown 192.0.2.1", "2001:db8::1"])
def test_redacts_address_fallbacks(name):
    assert display_name(device(name)) == "Network interface"
