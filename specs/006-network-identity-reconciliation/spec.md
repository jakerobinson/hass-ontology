# 006 Network identity reconciliation

As a household administrator, I want network clients associated with existing hardware without multiplying physical devices or exposing network addresses in the graph.

## Acceptance criteria

1. A provider reports a client as a NetworkInterface keyed by its HA registry ID. Regular devices retain their IDs. Interfaces own their entities and may be linked from one physical Device.
2. Only a unique exact hardware address match establishes automatic ownership. Ignore case and standard separators. Reject malformed, zero and multicast addresses. Never infer ownership from names or IPs.
3. Ambiguous and unmatched interfaces remain visible without automatic ownership. Temporary provider outages preserve the last known relationship. Manual relationships survive reconciliation.
4. Full and incremental sync converge after client removal, new hardware, connection changes and repeat imports. Preserve existing graph object identity on upgrade.
5. A second provider must be usable without changing matching logic. No raw MAC or IP in new identity properties or logs.

## Scope
Manual override UI, cross-provider interface coalescing and traffic history are deferred. A randomized MAC can produce another interface but must never create a new physical device.
