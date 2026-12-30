"""Verify graph identity against a disposable Memgraph database."""

from types import SimpleNamespace as Obj
from unittest.mock import patch

from custom_components.ontology import graph_builder as builder
from custom_components.ontology.const import SOURCE_HOME_ASSISTANT


async def test_network_import_and_reassignment(memgraph_client):
    graph = memgraph_client
    mac = "02:00:00:aa:bb:01"
    client = Obj(
        id="client",
        name="interface",
        name_by_user=None,
        model="Client (Wired)",
        config_entries=["config"],
        identifiers={("eero", "42")},
    )
    host = Obj(
        id="host",
        name="host",
        name_by_user=None,
        model="NAS",
        manufacturer=None,
        area_id=None,
        connections={("mac", mac)},
    )
    devices = {"host": host, "client": client}
    account = Obj(networks=[Obj(clients=[Obj(known_id="42", mac=mac)])])
    entry = Obj(runtime_data=Obj(account=account))
    hass = Obj(config_entries=Obj(async_get_entry=lambda key: entry))
    await graph.run_query(
        "CREATE (:Device {ha_id:'client',source:$source})", {"source": SOURCE_HOME_ASSISTANT}
    )

    async def owners():
        return await graph.run_query(
            "MATCH (d:Device)-[:HAS_INTERFACE]->(i:NetworkInterface) RETURN d.ha_id AS owner"
        )

    with patch.object(builder.dr, "async_get", return_value=Obj(devices=devices)):
        await builder.collect_devices(hass, graph)
        await builder.collect_devices(hass, graph)
        assert await owners() == [{"owner": "host"}]
        assert await graph.run_query("MATCH (d:Device) RETURN count(d) AS n") == [{"n": 1}]
        assert await graph.run_query("MATCH (i:NetworkInterface) RETURN count(i) AS n") == [
            {"n": 1}
        ]
        entry.runtime_data = None
        await builder.update_device(hass, graph, "client")
        assert await owners() == [{"owner": "host"}]
        entry.runtime_data = Obj(account=account)
        host.connections.clear()
        await builder.update_device(hass, graph, "host")
        assert await owners() == []
        await graph.run_query(
            "MATCH (i:NetworkInterface) CREATE (:Device {ha_id:'manual'})"
            "-[:HAS_INTERFACE {source:'user'}]->(i)"
        )
        host.connections.add(("mac", mac))
        await builder.update_device(hass, graph, "host")
        assert await owners() == [{"owner": "manual"}]
        del devices["client"]
        await builder.update_device(hass, graph, "client")
        assert await graph.run_query("MATCH (i:NetworkInterface) RETURN i.ha_id AS id") == []
