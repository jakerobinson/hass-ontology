# Fork maintenance

This fork tracks [hannovdm/hass-ontology](https://github.com/hannovdm/hass-ontology). Keep dashboard fixes on a separate branch for upstream review. Main also pins GraphQL 16.16.0 for Apollo Server 5 and leaves the Bolt host port unpublished by default. Use Home Assistant discovery for the internal connection. External Bolt clients require explicit network configuration.

Before merging changes from upstream, review the adapter fixes and [issue #10](https://github.com/hannovdm/hass-ontology/issues/10). From `memgraph_addon/graphql`, run `npm ci` and `npm test` on Node 22 or newer. Check snapshot, search, detail and expansion through Home Assistant after rebuilding. Keep existing local app data backed up and preserve the app identifier during upgrades.
