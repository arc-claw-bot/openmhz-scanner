#!/usr/bin/env python3
"""
Scanner Pipeline — Main orchestrator.

1. Fetch calls from OpenMHz (browser-cached or direct)
2. Filter to relevant talkgroups
3. Download audio (direct, no auth)
4. Transcribe with Whisper
5. Store in PostgreSQL
6. Detect alerts
7. Update dashboard JSON
"""

import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config_loader import load_config
from openmhz_client import fetch_calls_via_osascript, download_audio, cleanup_audio, load_cached_calls
from transcribe import transcribe_audio
from alerts import check_alerts
from radio_codes import annotate_transcript
from db import init_db, store_call, get_processed_ids
from update_dashboard import update_dashboard_json

CACHE_DIR = os.environ.get("SCANNER_CACHE_DIR", "/tmp/scanner_cache")
STATE_FILE = os.path.join(CACHE_DIR, "pipeline_state.json")

logger = logging.getLogger(__name__)


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            return json.load(f)
    return {"last_call_time": None, "runs": 0}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, 'w') as f:
        json.dump(state, f)


def run_pipeline(fetch_new=True, max_calls=50):
    """Run the complete scanner pipeline. Returns dict with results summary."""
    start = time.time()
    config = load_config()
    state = load_state()
    talkgroups = config.get("talkgroups", {})

    init_db()
    processed_ids = get_processed_ids()

    if fetch_new:
        calls = fetch_calls_via_osascript(max_calls)
    else:
        calls = load_cached_calls()

    if not calls:
        logger.warning("No calls to process")
        update_dashboard_json(config)
        return {"status": "no_calls", "duration": time.time() - start}

    new_count = 0
    transcribed = 0
    alerts_found = []

    for call in calls:
        call_id = call.get("_id", "")
        if call_id in processed_ids:
            continue

        tg_num = str(call.get("talkgroupNum", ""))
        tg_info = talkgroups.get(tg_num)
        category = tg_info["category"] if tg_info else "other"
        tg_name = tg_info["alpha"] if tg_info else f"TG {tg_num}"

        audio_url = call.get("url", "")
        call_time = call.get("time", "")
        duration = call.get("len", 0)
        emergency = call.get("emergency", False)

        if duration < 2:
            continue

        audio_path = download_audio(audio_url, call_id)
        if not audio_path:
            continue

        transcript = transcribe_audio(audio_path)

        if not transcript:
            record = {
                "call_id": call_id, "timestamp": call_time,
                "talkgroup": tg_num, "talkgroup_name": tg_name,
                "category": category, "duration_sec": duration,
                "audio_url": audio_url, "transcript": None,
                "annotated_transcript": None,
                "is_alert": emergency,
                "alert_reason": "Emergency flag" if emergency else None,
                "src_tags": [s.get("tag", "") for s in call.get("srcList", []) if s.get("tag")]
            }
            store_call(record)
            new_count += 1
            continue

        annotated_transcript = annotate_transcript(transcript)
        alert_info = check_alerts(transcript, tg_num, config)
        is_alert = alert_info["is_alert"] or emergency

        record = {
            "call_id": call_id, "timestamp": call_time,
            "talkgroup": tg_num, "talkgroup_name": tg_name,
            "category": category, "duration_sec": duration,
            "audio_url": audio_url, "transcript": transcript,
            "annotated_transcript": annotated_transcript,
            "is_alert": is_alert,
            "alert_reason": alert_info.get("reason"),
            "keywords": alert_info.get("keywords", []),
            "location_mentions": alert_info.get("locations", []),
            "src_tags": [s.get("tag", "") for s in call.get("srcList", []) if s.get("tag")]
        }

        store_call(record)
        new_count += 1
        transcribed += 1
        if is_alert:
            alerts_found.append(record)

        logger.info(f"{'🚨' if is_alert else '📻'} [{tg_name}] {transcript[:80]}")

    update_dashboard_json(config)
    cleanup_audio(older_than_hours=1)

    state["runs"] = state.get("runs", 0) + 1
    state["last_run"] = datetime.now(timezone.utc).isoformat()
    if calls:
        state["last_call_time"] = calls[0].get("time")
    save_state(state)

    duration = time.time() - start
    result = {
        "status": "success",
        "duration": round(duration, 1),
        "calls_fetched": len(calls),
        "new_processed": new_count,
        "transcribed": transcribed,
        "alerts": len(alerts_found),
        "alert_details": [
            {"talkgroup": a["talkgroup_name"], "reason": a["alert_reason"], "text": a["transcript"][:100]}
            for a in alerts_found
        ]
    }
    logger.info(f"Pipeline done: {new_count} new, {transcribed} transcribed, {len(alerts_found)} alerts in {duration:.1f}s")
    return result


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler("/tmp/scanner_pipeline.log")]
    )
    result = run_pipeline()
    print(f"\n{'='*40}")
    print(f"📻 Scanner Pipeline Results")
    print(f"{'='*40}")
    print(f"Status: {result['status']}")
    print(f"Duration: {result.get('duration', 0)}s")
    print(f"Calls fetched: {result.get('calls_fetched', 0)}")
    print(f"New processed: {result.get('new_processed', 0)}")
    print(f"Transcribed: {result.get('transcribed', 0)}")
    print(f"Alerts: {result.get('alerts', 0)}")
    for alert in result.get('alert_details', []):
        print(f"\n  🚨 [{alert['talkgroup']}] {alert['reason']}")
        print(f"     {alert['text']}")


if __name__ == "__main__":
    main()
