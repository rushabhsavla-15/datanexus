# Data Nexus technical documentation

Start with the [complete technical documentation](DATA_NEXUS_COMPLETE_TECHNICAL_DOCUMENTATION.md). It follows a collection run from project setup to a reviewed dataset and explains how to operate the system.

| Reader | Start here |
|---|---|
| CTO, engineering manager, technical stakeholder | [Executive overview](01_EXECUTIVE_OVERVIEW.md), [Architecture](02_SYSTEM_ARCHITECTURE.md), [Roadmap](15_KNOWN_LIMITATIONS_AND_ROADMAP.md) |
| New developer | [Technology stack](03_TECHNOLOGY_STACK.md), [Modules](04_FEATURES_AND_MODULES.md), [Workflows](05_USER_WORKFLOWS.md) |
| Desktop and annotation engineers | [Workflows](05_USER_WORKFLOWS.md), [X-AnyLabeling](06_XANYLABELING_INTEGRATION.md), [Storage](07_NAS_AND_STORAGE_ARCHITECTURE.md) |
| Backend and integration engineers | [Processing and recovery](08_BACKGROUND_PROCESSING_AND_RECOVERY.md), [Database](09_DATABASE_AND_DATA_MODEL.md), [API](10_API_REFERENCE.md) |
| Platform operators | [Deployment](11_DEPLOYMENT_AND_CONFIGURATION.md), [Monitoring](12_MONITORING_AND_TROUBLESHOOTING.md), [Security](13_SECURITY_AND_ACCESS_CONTROL.md) |
| Maintainers and reviewers | [Development improvements](14_DEVELOPMENT_IMPROVEMENTS.md), [Roadmap](15_KNOWN_LIMITATIONS_AND_ROADMAP.md) |

## Evidence and scope

The documentation audit was performed on 16 December 2026. It compared the working tree, repository history, running Compose inventory, deployed OpenAPI, and PostgreSQL catalog metadata. Current working-tree behavior, historical evidence, and the observed deployment are identified when they differ. See [scope and verification](DATA_NEXUS_COMPLETE_TECHNICAL_DOCUMENTATION.md#scope-and-verification).

Editable diagrams are available under [diagrams](diagrams/). The [older guides](guides/) and [architecture references](architecture/) remain useful as historical context.
