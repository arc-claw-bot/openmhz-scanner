#!/usr/bin/env python3
"""
OpenMHz Live Feed — Real-time call ingestion via Socket.IO.
Push-based updates — no polling, no Cloudflare issues.
"""

import json
import logging
import os
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import socketio

sys.path.insert(0, str(Path(__file__).parent))

from config_loader import load_config, get_system
from openmhz_client import download_audio, cleanup_audio, ensure_dirs
from transcribe import transcribe_audio
from alerts import check_alerts
from radio_codes import annotate_transcript
from db import init_db, store_call, get_processed_ids
from update_dashboard import update_dashboard_json

logger = logging.getLogger("openmhz-live")

stats = {
    "connected": False,
    "calls_received": 0,
    "calls_processed": 0,
    "alerts": 0,
    "errors": 0,
    "last_call": None,
    "started": None
}


def process_call(call_data, config, processed_ids):
    """Process a single incoming call."""
    try:
        call = call_data if isinstance(call_data, dict) else json.loads(call_data)
        call_id = call.get("_id", "")
        if call_id in processed_ids:
            return

        stats["calls_received"] += 1
        talkgroups = config.get("talkgroups", {})
        tg_num = str(call.get("talkgroupNum", ""))
        tg_info = talkgroups.get(tg_num)
        category = tg_info["category"] if tg_info else "other"
        tg_name = tg_info["alpha"] if tg_info else f"TG {tg_num}"

        audio_url = call.get("url", "")
        call_time = call.get("time", "")
        duration = call.get("len", 0)
        emergency = call.get("emergency", False)

        if duration < 2:
            return

        audio_path = download_audio(audio_url, call_id)
        if not audio_path:
            return

        transcript = transcribe_audio(audio_path)
        annotated = annotate_transcript(transcript) if transcript else None
        alert_info = check_alerts(transcript, tg_num, config) if transcript else {"is_alert": False}
        is_alert = alert_info.get("is_alert", False) or emergency

        record = {
            "call_id": call_id,
            "timestamp": call_time,
            "talkgroup": tg_num,
            "talkgroup_name": tg_name,
            "category": category,
            "duration_sec": duration,
            "audio_url": audio_url,
            "transcript": transcript,
            "annotated_transcript": annotated,
            "is_alert": is_alert,
            "alert_reason": alert_info.get("reason") or ("Emergency flag" if emergency else None),
            "keywords": alert_info.get("keywords", []),
            "location_mentions": alert_info.get("locations", []),
            "src_tags": [s.get("tag", "") for s in call.get("srcList", []) if s.get("tag")]
        }

        store_call(record)
        processed_ids.add(call_id)
        stats["calls_processed"] += 1
        stats["last_call"] = call_time

        if is_alert:
            stats["alerts"] += 1
            logger.warning(f"🚨 [{tg_name}] {alert_info.get('reason','')}: {(transcript or '')[:80]}")
        else:
            logger.info(f"📻 [{tg_name}] {(transcript or 'no transcript')[:80]}")

        update_dashboard_json(config)

    except Exception as e:
        stats["errors"] += 1
        logger.error(f"Error processing call: {e}")


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("/tmp/scanner_live.log", mode='a')
        ]
    )

    config = load_config()
    system = get_system()
    api_base = config.get("api_base", "https://api.openmhz.com")

    logger.info(f"🤖📡 OpenMHz Live Feed starting for system: {system}")

    init_db()
    ensure_dirs()
    processed_ids = get_processed_ids()

    sio = socketio.Client(
        reconnection=True,
        reconnection_attempts=0,
        reconnection_delay=5,
        reconnection_delay_max=60,
        logger=False,
        engineio_logger=False
    )

    @sio.event
    def connect():
        stats["connected"] = True
        logger.info(f"✅ Connected to OpenMHz — subscribing to {system}")
        filter_set = {
            "filterCode": "",
            "filterType": "all",
            "filterName": "OpenMHz",
            "filterStarred": False,
            "shortName": system
        }
        sio.emit("start", json.dumps(filter_set))

    @sio.on("new message")
    def on_new_message(data):
        process_call(data, config, processed_ids)

    @sio.on("calls")
    def on_calls(data):
        if isinstance(data, list):
            for call in data:
                process_call(call, config, processed_ids)
        else:
            process_call(data, config, processed_ids)

    @sio.event
    def disconnect():
        stats["connected"] = False
        logger.warning("❌ Disconnected — will reconnect...")

    @sio.event
    def connect_error(data):
        logger.error(f"Connection error: {data}")

    running = True

    def handle_signal(signum, frame):
        nonlocal running
        running = False
        logger.info("Shutting down...")
        try:
            sio.emit("stop")
            sio.disconnect()
        except Exception:
            pass

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    stats["started"] = datetime.now(timezone.utc).isoformat()

    try:
        sio.connect(api_base, transports=["websocket", "polling"])
        while running:
            time.sleep(300)
            cleanup_audio(older_than_hours=1)
            config.update(load_config())
            logger.info(f"📊 Stats: {stats['calls_processed']} processed, {stats['alerts']} alerts, {stats['errors']} errors")
    except KeyboardInterrupt:
        pass
    finally:
        try:
            sio.disconnect()
        except Exception:
            pass
        logger.info(f"Scanner stopped. Final stats: {json.dumps(stats)}")


if __name__ == "__main__":
    main()
