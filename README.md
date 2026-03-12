# 📻 OpenMHz Scanner

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Built with OpenClaw](https://img.shields.io/badge/Built%20with-OpenClaw-orange)](https://openclaw.ai)

Monitor and transcribe P25 radio traffic from any [OpenMHz](https://openmhz.com) system — police, fire, EMS. Automatic transcription with Whisper, radio code decoding, configurable alert detection, incident grouping, and a live dashboard widget.

## Features

- **Any OpenMHz System** — configure the short name and talkgroups for your area
- **Cloudflare Bypass** — Playwright browser automation or Socket.IO live feed
- **Local Transcription** — OpenAI Whisper (no cloud API, runs on your machine)
- **Radio Code Decoding** — 10-codes, signal codes, fire/EMS codes annotated inline
- **Smart Alerts** — configurable keywords, locations, priority talkgroups with coherence filtering
- **Incident Grouping** — cross-agency correlation (fire + police + EMS on same event)
- **Dashboard Widget** — embeddable HTML with real-time refresh
- **Three Run Modes** — one-shot, daemon (polling), or live (Socket.IO push)

## Quick Start

```bash
# 1. Install dependencies
pip install openai-whisper psycopg2-binary python-socketio[client] playwright
playwright install chromium
brew install ffmpeg  # or apt install ffmpeg

# 2. Create database
createdb scanner_db

# 3. Configure your system
cp references/config-example.json config.json
# Edit config.json — set your OpenMHz system short name and talkgroups

# 4. Initialize database
cd scripts && python3 db.py

# 5. Run the pipeline
SCANNER_CONFIG=../config.json python3 run_pipeline.py
```

## Configuration

Edit `config.json`:

| Field | Description |
|-------|-------------|
| `system` | OpenMHz short name (from the URL, e.g., `knoxtnp25`) |
| `name` | Human-readable system name |
| `talkgroups` | Map of talkgroup numbers → `{alpha, desc, category}` |
| `alert_keywords.high` | Keywords that trigger high-priority alerts |
| `alert_keywords.medium` | Keywords for medium-priority alerts |
| `alert_keywords.location` | Place names of interest |
| `priority_talkgroups` | Talkgroup numbers that boost alert priority |
| `location_talkgroups` | Talkgroup numbers that always flag as location-relevant |

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENMHZ_SYSTEM` | from config | Override system short name |
| `SCANNER_DB_NAME` | `scanner_db` | PostgreSQL database |
| `SCANNER_DB_HOST` | `localhost` | PostgreSQL host |
| `SCANNER_DASHBOARD_FILE` | `./dashboard/scanner.json` | Dashboard JSON path |
| `SCANNER_CONFIG` | `./config.json` | Config file path |
| `WHISPER_MODEL` | `small` | Whisper model (tiny/base/small/medium/large) |
| `SCANNER_POLL_INTERVAL` | `60` | Daemon polling interval (seconds) |

## Run Modes

### One-shot
```bash
python3 scripts/run_pipeline.py
```

### Daemon (continuous polling)
```bash
python3 scripts/daemon.py
```

### Live Feed (Socket.IO)
```bash
python3 scripts/openmhz_live.py
```

### Cron
```bash
*/5 6-23 * * * cd /path/to/openmhz-scanner/scripts && SCANNER_CONFIG=../config.json bash cron_run.sh
```

## Dashboard

The pipeline writes `scanner.json` with events, incidents, and stats. Embed the included widget:

```html
<script>const SCANNER_JSON_URL = "/path/to/scanner.json";</script>
<script src="assets/dashboard-widget.html"></script>
```

Or open `assets/dashboard-widget.html` directly as a standalone page.

## Finding Your System

1. Visit [openmhz.com/systems](https://openmhz.com/systems)
2. Click your local P25 system
3. The short name is in the URL: `openmhz.com/system/{short_name}`
4. Browse talkgroups on the system page to build your config

## License

MIT

---

*Built with [OpenClaw](https://openclaw.ai) 🤖*
