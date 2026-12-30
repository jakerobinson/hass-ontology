# Network identity checks

Back up the graph and integration before installing. Restart Core after updating the integration. Once the network provider is loaded, run ontology.resync. No provider credentials or extra polling are needed. eero clients must already be enabled in Home Assistant.

## Inspect the import

Use the read-only ontology query service. Group client observations by source and resolution.

```cypher
MATCH (i:NetworkInterface)
RETURN i.integration AS provider, i.resolution AS resolution,
       count(i) AS records, count(DISTINCT i.ha_id) AS distinct_interfaces
```

Check for repeated ownership and devices still classified twice. Both queries should return no rows.

```cypher
MATCH (d:Device)-[:HAS_INTERFACE]->(i:NetworkInterface)
WITH i.ha_id AS id, count(d) AS owners WHERE owners > 1 RETURN id, owners
```

```cypher
MATCH (d:Device), (i:NetworkInterface) WHERE d.ha_id = i.ha_id RETURN i.ha_id AS id
```

Repeat the sync with unchanged input and compare results. Investigate ambiguous records in the device registry before assigning an owner. Unavailable means no trustworthy observation was available at sync time. An existing link can remain while the provider recovers. A previously recorded manual relationship takes precedence over automatic linking.

## Add a provider

Implement the Provider protocol in network_identity.py and register the adapter in PROVIDERS. Use accepts to identify client registry entries without needing a live connection. Return a mapping from registry IDs to MAC strings from observations using only already-loaded data. Never resolve ownership inside an adapter. Use a unique provider domain and add fixtures for offline clients, missing data, and hardware collisions.

The graph keeps the Home Assistant registry ID for every interface. Only exact unique MAC matches produce automatic links. Client names, changing IPs and private Wi-Fi addresses are insufficient to deduce that two interfaces belong to the same physical host. Interface entities use HAS_ENTITY. Device ownership uses HAS_INTERFACE. Existing device-only views do not automatically traverse this extra hop.
