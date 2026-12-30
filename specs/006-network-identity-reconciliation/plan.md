# Implementation plan

Use an adapter protocol to classify registry records and read observations locally. First adapter reads the eero runtime, including offline clients. Build a reverse MAC index excluding all provider clients. Compute owner candidates independently of provider names. Use HA IDs as stable keys and parameterized Cypher for writes.

Schema 3.1 extends 3.0 with Device → HAS_INTERFACE → NetworkInterface → HAS_ENTITY → Entity. Migrate generated client nodes in place on sync. Accept the earlier 2.0 upgrade path. Keep user-managed edges outside generated cleanup. Refresh links on registry changes and full sync. Do not poll the network.

Verify with synthetic registries, mocked graph writes and the Python suite. For deployment, compare distinct IDs and ownership before and after two syncs. Roll back with the previous integration and graph backup.
