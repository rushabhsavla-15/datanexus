# DataNexus desktop annotator

The desktop client downloads assignments, opens work in X-AnyLabeling, and submits annotations to the DataNexus server. Install it on the annotator's workstation.

## Set up and launch

Install Python 3.10 or newer with Tkinter. From this directory, create a local Python environment and install the client dependencies. Set `SERVER_URL` in the new `.env` before launching the app. Use the address supplied by your admin. The default Compose desktop gateway is on port `8083`. Leave `ROOT` unset to use the default workspace under your home directory, or set it to a directory you can write to.

**Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements_agent.txt
cp .env.example .env
# Edit .env before launching.
./run_gui.sh
```

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements_agent.txt
Copy-Item .env.example .env
# Edit .env before launching.
.\run_gui.bat
```

For a desktop shortcut, run `setup_desktop.sh` on Linux or `setup_desktop.bat` on Windows. The installer generates the shortcut for the current installation directory.

## Source layout

- [desktop_app.py](desktop_app.py) is the graphical entry point.
- [annotator_agent/](annotator_agent/) handles server requests, local caching, and activity tracking. Use `run_agent.sh` or `run_agent.ps1` to launch the command-line agent.
- [assets/](assets/) contains the icons used by the app and shortcut installer.
