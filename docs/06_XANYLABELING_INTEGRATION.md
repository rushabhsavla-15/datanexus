# X-AnyLabeling integration

## Verified integration boundary

The repository includes the client launcher, Tkinter GUI, agent, SQLite cache and HTTP client. The separately installed editor environment and standalone client directory supplied in the request were absent at their specified paths. The audit therefore uses the repository copy in `local-app/`. The reported editor package `x-anylabeling-cvhub` 4.3.4 on Python 3.12.3 and standalone client Python 3.14.7 are workstation inventory supplied by the requester.

| Component | Actual responsibility |
|---|---|
| `run_gui.sh` and `run_gui.bat` | Select the local interpreter and launch `desktop_app.py` from the client installation |
| `desktop_app.py` | Present assignments, configure the connection, orchestrate download and submission, and open the editor |
| `AnnotatorAgent.find_xanylabeling()` | Look for the configured executable on PATH, known binary locations and the named editor environment |
| `AnnotatorAgent.launch_xanylabeling()` | Run the executable with the active folder as input and output. It has a Linux login-shell fallback and Qt compatibility flags |
| Desktop SQLite and activity outbox | Keep manifest/download bookkeeping and queue observable sidecar changes locally |
| Editor | Load images and sidecars from local disk and write annotation JSON into the working folder |

[Linux launcher](../local-app/run_gui.sh) · [Windows launcher](../local-app/run_gui.bat) · [Desktop GUI](../local-app/desktop_app.py) · [Agent and editor launch](../local-app/annotator_agent/agent.py) · [Activity outbox](../local-app/annotator_agent/activity.py)

## Interpreter separation

The client is a lightweight Tkinter/HTTPX application. The editor has its own Qt, vision and model dependencies. Both can use their own Python versions because the client launches the editor as a subprocess and exchanges images and JSON through the filesystem. The repository editor lookup can find the executable in `~/xanylabeling-venv-new/bin/`. The packaged desktop setup does not provision that editor environment.

## Checkpoints, hooks and image-open status

The repository contains no `annotator_agent/xany_checkpoint.py`, and its launch path invokes the editor executable directly. No custom editor hook installation was verified. A separately deployed wrapper, its resume algorithm, and its hotkeys remain undocumented because the standalone source and editor environment could not be inspected.

To verify this integration on a workstation, check which executable `find_xanylabeling()` resolved and which Python interpreter the launcher uses. Select a ready assignment, download a small batch, and confirm the editor opens the active folder and saves a readable sidecar alongside the image. Inspect the client and server submission records after upload. Editor startup failures and server submission failures have different evidence and should be reproduced separately.

The verified persistence mechanisms are assignment manifests, generation values, local SQLite cache records, sidecar observation and backups. These support recovery of assignment work. Watching a sidecar change is independent of detecting a successful image open. Image-open tracking, `opened_status` and the proposed green/gray indicators remain unverified and are classified as planned in this reference.

[Local cache](../local-app/annotator_agent/local_cache.py) · [Activity tracking](../local-app/annotator_agent/activity.py) · [Desktop API client](../local-app/annotator_agent/api_client.py) · [Roadmap](15_KNOWN_LIMITATIONS_AND_ROADMAP.md)
