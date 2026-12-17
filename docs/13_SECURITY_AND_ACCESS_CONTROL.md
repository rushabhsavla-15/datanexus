# Security and access control

## Authentication and privileges

The auth router checks Argon2 password hashes, applies Redis-backed login rate limiting and produces signed JWTs. Login sets an HTTP-only session cookie and a separate readable CSRF cookie. Cookie-authenticated mutating requests require the CSRF header and cookie to match. The browser and desktop can provide bearer tokens. Authorization reloads the active account and evaluates roles and resource checks. Logout clears cookies. Review password, token and device lifecycle policies against deployment requirements.

| Area | Enforcement |
|---|---|
| Administrative and project APIs | Role dependencies such as administrator or data engineer, with route-specific permissions |
| Annotation APIs | Active identity, assignment ownership and generation checks where declared, review-role checks for privileged operations |
| Curation connector/config routes | API-key dependencies where configured. Some compatibility flows accept legacy API-key credentials |
| WebSocket job progress | Explicit token or API-key checks in the WebSocket handler |
| Reporting | Role-restricted report and history routes |
| Database | Service credentials supplied by configuration. Schema separation is logical, so deployment privileges require a separate review |

[Password, token and credential helpers](../backend/app/core/security.py) · [Permissions](../backend/app/core/permissions.py) · [Auth and sessions](../backend/app/auth/router.py) · [WebSocket](../backend/app/curation/api/ws/job_progress_ws.py)

## Credentials, files and network

NAS credentials are encrypted in server records and decrypted when creating a connection configuration. API responses omit the stored password value. NAS adapters normalize and constrain relative paths. The client downloads media onto workstation disk and stores session state locally, so workstation access and disk protection matter. Deployment examples include exposed development ports and a bootstrap admin command. Review HTTPS, cookie security, proxy trust, network segmentation, ports, and secret storage before broader exposure. NAS adapters have different guarantees. The SFTP adapter currently accepts unknown host keys, so authenticated transport does not establish a pinned server identity.

[Credential service](../backend/app/curation/services/nas_config_service.py) · [Connection safety](../backend/app/curation/connectors/nas/base.py) · [SFTP adapter](../backend/app/curation/connectors/nas/sftp_client.py) · [Desktop state](../local-app/annotator_agent/agent.py) · [Compose](../docker-compose.yml)

## Recommended controls

| Finding | Recommended action |
|---|---|
| Development mappings for database, Redis and Flower | Restrict to trusted internal networks or loopback and authenticate administrative access |
| Bootstrap and configured signing material | Provision accounts with managed secrets. Rotate keys and remove production bootstrap defaults |
| Compatibility API-key path and query tokens | Review necessity, reduce token scopes, and ensure access logs omit credentials |
| Host-key acceptance | Configure trusted NAS host keys and add change alerts |
| Workstation tokens and downloaded media | Apply per-user permissions, device protection and defined local retention |
| Different storage and review transactions | Audit material writes, verify checksums, and log mismatches with resource IDs |
| Archive restore and version retention | Maintain independent backups and test recovery with verified hashes |

No live passwords, tokens, private keys, connection strings or sensitive controller configuration are included in this package.
