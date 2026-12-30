# Upgrade to v7

1. Check project and personal skill directories. Keep a backup outside discovery paths of any customized `data-engineering-best-practices` (v4/v5) or `data-engineering` (v6). Disable the older copy in the client before enabling the replacement.
2. Follow [Install](../README.md#other-ways-to-install). Choose one core per client. The Claude plugin already includes the core. Restart the agent and check the skills list.
3. Try a read-only review on a local example. To revert, disable the preview and restore the previous directory.

The portable name stays `data-engineering`. DESIGN, BUILD and REVIEW remain.
OPERATE becomes DIAGNOSE or INCIDENT, MODERNIZE becomes MIGRATE, and GUIDE
routes to TEACH or DESIGN. DOCUMENT covers runbooks and postmortems.

The previous named bundles, provider profiles, JSON output schema and ODCS
3.1 profile are not v7 interfaces. Keep integrations pinned to
[the v6 revision](https://github.com/madhukoseke/de-skills/tree/3c9197b59461354f2249b9120d5226b5a7359324)
until they use the portable skill, their own response contract and the
bundled ODCS 3.2.0 schema. Check utility flags with `--help` before upgrading jobs.
