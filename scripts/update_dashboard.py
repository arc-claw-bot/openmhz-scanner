#!/usr/bin/env python3
"""
Update dashboard scanner.json from PostgreSQL data.
Output path configurable via SCANNER_DASHBOARD_FILE env var.
"""

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from config_loader import get_dashboard_path, load_config
from db import get_recent_calls, get_stats
from incidents import group_calls_into_incidents, get_incident_timeline

logger = logging.getLogger(__name__)


def update_dashboard_json(config=None):
    """Generate and write scanner.json for the dashboard."""
    if config is None:
        config = load_config()

    dashboard_file = get_dashboard_path()
    os.makedirs(dashboard_file.parent, exist_ok=True)

    calls = get_recent_calls(hours=24, limit=100)
    stats = get_stats()

    events = []
    for call in calls:
        events.append({
            "timestamp": call["timestamp"].isoformat() if hasattr(call["timestamp"], "isoformat") else str(call["timestamp"]),
            "type": call.get("category", "other"),
            "talkgroup": call.get("talkgroup_name", "Unknown"),
            "transcript": call.get("transcript", ""),
            "annotated_transcript": call.get("annotated_transcript", ""),
            "isAlert": call.get("is_alert", False),
            "alertReason": call.get("alert_reason"),
            "duration": call.get("duration_sec", 0),
            "srcTags": call.get("src_tags", [])
        })

    incidents = group_calls_into_incidents(calls) if calls else []
    incident_timeline = get_incident_timeline(incidents, hours=24)

    system = config.get("system", "unknown")
    system_name = config.get("name", system)

    dashboard_data = {
        "lastUpdate": datetime.now(timezone.utc).isoformat(),
        "status": "online" if events else "initializing",
        "system": {
            "shortName": system,
            "name": system_name,
            "status": "online" if events else "checking"
        },
        "recentEvents": events,
        "incidents": incidents,
        "incidentTimeline": incident_timeline,
        "stats": {
            "totalCalls": stats.get("totalCalls", 0),
            "todayCalls": stats.get("todayCalls", 0),
            "alertsSent": stats.get("alertsSent", 0),
            "lastAlert": stats.get("lastAlert"),
            "categories": stats.get("categories", {}),
            "incidentCount": len(incidents),
            "activeIncidents": len([i for i in incidents if i.get("is_alert")])
        }
    }

    tmp_path = str(dashboard_file) + ".tmp"
    with open(tmp_path, 'w') as f:
        json.dump(dashboard_data, f, indent=2, default=str)
    os.rename(tmp_path, str(dashboard_file))

    logger.info(f"Dashboard updated: {len(events)} events, {stats.get('todayCalls', 0)} today")
    return dashboard_data


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = update_dashboard_json()
    print(json.dumps(result, indent=2, default=str)[:500])
