# Technology stack

Versions were read from the frontend lockfile or observed in the running containers on 16 December 2026. The two requested workstation installations are reported by the requester.

| Layer | Technology | Version | Purpose |
|---|---|---|---|
| Frontend | React and React DOM | 19.2.8 locked | Browser UI |
| Frontend | React Router, TanStack Query | 7.18.2, 5.101.4 locked | Routing, queries, retries, cache invalidation |
| Frontend | TypeScript, Vite | 6.0.3, 8.2.1 locked | Typed source, development proxy and production bundle |
| Frontend | Tailwind CSS, Radix Dialog, Zod | 4.3.3, 1.1.23, 4.4.3 locked | Styling, UI primitives, schema validation |
| Backend | Python, FastAPI, Uvicorn | 3.13.18, 0.165.0, 0.54.0 deployed | Domain logic and ASGI serving |
| Validation | Pydantic, Pydantic Settings | 2.14.4, 2.16.3 deployed | Data contracts and environment settings |
| Database | PostgreSQL, SQLAlchemy, psycopg, Alembic | 16.16 server; 2.1.9, 3.3.9, 1.20.1 Python packages | Durable records, SQL mapping, driver and migrations |
| Coordination | Redis and redis-py | 7.4.12 server; 8.1.0 client | Broker and result backend, caching, locks, flags and progress |
| Workers | Celery, Flower | 5.7.0, 2.2.0 Python packages | Asynchronous execution, Beat schedules and task monitoring |
| Media | OpenCV headless, Pillow, NumPy, FFmpeg | 4.14.0.94, 13.0.0, 2.5.5, 7.1.5 | Video and image decoding, visual comparison and transforms |
| Model | Local SAM3 package, PyTorch, torchvision | 0.1.0 package; 2.6.0+cu124, 0.21.0+cu124 | Relevance, masks and draft annotation. The UI uses the SAM 3.1 label |
| Storage | Paramiko, smbprotocol, rclone | 5.1.0, 1.17.0, 1.60.1-DEV | SFTP, SMB and legacy remote workflows |
| Auth | PyJWT, argon2-cffi, cryptography | 2.15.1, 25.1.0, 50.0.2 | Signed session tokens, password hashing, credential encryption |
| Desktop client | Python, Tkinter, HTTPX, SQLite | Client Python 3.14.7 reported; Python 3.10+ documented; HTTPX >=0.27.0 declared | Workstation GUI, HTTP transfer, local activity and cache |
| Editor | X-AnyLabeling, x-anylabeling-cvhub | 4.3.4 on Python 3.12.3 reported | Human annotation in a separate environment |
| Deployment | Docker Engine, Compose, Nginx | 29.1.3, 2.40.3 vendor build, 1.27.5 deployed | Container orchestration and reverse proxy |
| Reporting | openpyxl, ReportLab | 3.1.5, 5.1.3 | Spreadsheet and PDF snapshots |
| Verification | Vitest, Playwright, pytest | 4.1.10 and 1.62.1 locked; pytest declared >=8.3.0 | Frontend and backend regression testing |

The connector registry covers NAS Share, YouTube, web image search, Kaggle, Roboflow, COCO, Open Images, Pascal VOC, Visual Genome, DAVIS, SUN RGB-D, nuScenes and KITTI. Credentialed sources use configured provider credentials and each connector has its own discovery and request logic. NAS adapter selection also supports mounted local filesystems, FTP, WebDAV and optional NFS.

[Frontend package and lock](../frontend/package-lock.json) · [Backend dependencies](../backend/pyproject.toml) · [Backend lock](../backend/uv.lock) · [Curation registry](../backend/app/curation/tasks/discovery_tasks.py) · [Desktop requirements](../local-app/requirements_agent.txt)
