---
name: openmhz-scanner
description: >
  Monitor and transcribe P25 radio traffic from OpenMHz systems (police, fire, EMS).
  Fetches calls via Playwright browser (Cloudflare bypass) or Socket.IO live feed,
  transcribes with Whisper, decodes radio 10-codes, detects configurable alerts,
  groups calls into incidents, and updates a dashboard JSON.
  Use when setting up radio scanner monitoring for any OpenMHz-listed P25 system,
  configuring talkgroup filters, alert keywords, or dashboard integration.
---

# OpenMHz Scanner

Monitor any P25 radio system on [OpenMHz](https://openmhz.com) with automatic transcription, alert detection, and dashboard integration.

## Overview

The scanner pipeline:
1. Fetches calls from OpenMHz (Playwright browser for Cloudflare bypass, or Socket.IO live feed)
2. Downloads audio from media2.openmhz.com (direct, no auth needed)
3. Transcribes with OpenAI Whisper (local, small model)
4. Decodes radio 10-codes and jargon inline
5. Detects alerts based on configurable keywords/locations/talkgroups
6. Groups related calls into incidents (cross-agency correlation)
7. Writes dashboard JSON for embedding

## Setup

### 1. Install Dependencies

```bash
# Python packages
pip install openai-whisper psycopg2-binary python-socketio[client] websocket-client

# Playwright (for Cloudflare bypass)
pip install playwright
playwright install chromium

# ffmpeg (audio conversion)
brew install ffmpeg   # macOS
# apt install ffmpeg  # Linux
```

### 2. Database

Requires PostgreSQL. Create a database:

```bash
createdb scanner_db
```

### 3. Configuration

Copy the example config and customize:

```bash
cp references/config-example.json config.json
```

Edit `config.json`:
- `system` — OpenMHz short name (find at openmhz.com/systems)
- `talkgroups` — map talkgroup numbers to names/categories
- `alert_keywords` — high/medium priority keywords and locations of interest
- `priority_talkgroups` — talkgroup numbers that boost alert priority
- `location_talkgroups` — talkgroup numbers that always flag as location-relevant

See `references/config-example.json` for a complete example using the Knox County, TN system.

### 4. Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENMHZ_SYSTEM` | (from config.json) | OpenMHz system short name |
| `SCANNER_DB_NAME` | `scanner_db` | PostgreSQL database name |
| `SCANNER_DB_HOST` | `localhost` | PostgreSQL host |
| `SCANNER_DASHBOARD_FILE` | `./dashboard/scanner.json` | Dashboard output path |
| `SCANNER_CONFIG` | `./config.json` | Path to config file |
| `WHISPER_MODEL` | `small` | Whisper model size (tiny/base/small/medium/large) |

## Running

### Manual (one-shot)

```bash
cd skills/openmhz-scanner/scripts
SCANNER_CONFIG=../config.json python3 run_pipeline.py
```

### Daemon Mode (continuous polling)

```bash
SCANNER_CONFIG=../config.json python3 daemon.py
```

Polls every 60 seconds. Graceful shutdown on SIGTERM/SIGINT.

### Live Mode (Socket.IO push)

```bash
SCANNER_CONFIG=../config.json python3 openmhz_live.py
```

Real-time push via Socket.IO — no polling, no Cloudflare issues.

### Cron Mode

```bash
# Every 5 minutes, 6 AM - 11 PM
*/5 6-23 * * * cd /path/to/openmhz-scanner/scripts && SCANNER_CONFIG=../config.json bash cron_run.sh
```

## Dashboard Integration

The pipeline writes a JSON file (default `./dashboard/scanner.json`) with:
- Recent events with transcripts and alert flags
- Incident groups (cross-agency correlation)
- Statistics (total calls, alerts, category breakdown)

Embed the included HTML widget (`assets/dashboard-widget.html`) or consume the JSON directly.

## Finding Your System

1. Visit [openmhz.com/systems](https://openmhz.com/systems)
2. Find your local P25 system
3. Note the **short name** from the URL (e.g., `knoxtnp25` from `openmhz.com/system/knoxtnp25`)
4. Browse the system page to identify relevant talkgroups

## Alert Tuning

Alerts are driven by `config.json`:

- **high**: Keywords that always trigger high-priority alerts (e.g., "structure fire", "active shooter")
- **medium**: Keywords for medium-priority alerts (e.g., "MVA", "gas leak")
- **location**: Place names of interest — mentions trigger location-based alerts
- **priority_talkgroups**: Talkgroup numbers where any keyword match is boosted to high priority
- **location_talkgroups**: Talkgroup numbers that always flag as location-relevant

The alert system includes coherence scoring to filter Whisper hallucinations and context checking for single-word matches.
