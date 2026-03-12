#!/usr/bin/env python3
"""
PostgreSQL storage for scanner calls.
Database name and host are configurable via env vars.
"""

import json
import logging
import psycopg2
from datetime import datetime, timezone, timedelta

from config_loader import get_db_name, get_db_host

logger = logging.getLogger(__name__)

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS scanner_calls (
    id SERIAL PRIMARY KEY,
    call_id TEXT UNIQUE NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    talkgroup TEXT,
    talkgroup_name TEXT,
    category TEXT,
    duration_sec FLOAT,
    audio_url TEXT,
    transcript TEXT,
    annotated_transcript TEXT,
    keywords TEXT[] DEFAULT '{}',
    is_alert BOOLEAN DEFAULT FALSE,
    alert_reason TEXT,
    location_mentions TEXT[] DEFAULT '{}',
    src_tags TEXT[] DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_scanner_ts ON scanner_calls(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_scanner_cat ON scanner_calls(category);
CREATE INDEX IF NOT EXISTS idx_scanner_alert ON scanner_calls(is_alert) WHERE is_alert = TRUE;
CREATE INDEX IF NOT EXISTS idx_scanner_call_id ON scanner_calls(call_id);

DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'scanner_calls' 
                   AND column_name = 'annotated_transcript') THEN
        ALTER TABLE scanner_calls ADD COLUMN annotated_transcript TEXT;
    END IF;
END $$;
"""


def get_conn():
    return psycopg2.connect(dbname=get_db_name(), host=get_db_host())


def init_db():
    """Create tables if they don't exist."""
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute(CREATE_TABLE)
        conn.commit()
        conn.close()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"DB init failed: {e}")
        raise


def store_call(record):
    """Store a single call record."""
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO scanner_calls 
                    (call_id, timestamp, talkgroup, talkgroup_name, category,
                     duration_sec, audio_url, transcript, annotated_transcript, keywords, 
                     is_alert, alert_reason, location_mentions, src_tags)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (call_id) DO NOTHING
            """, (
                record["call_id"],
                record["timestamp"],
                record.get("talkgroup"),
                record.get("talkgroup_name"),
                record.get("category"),
                record.get("duration_sec"),
                record.get("audio_url"),
                record.get("transcript"),
                record.get("annotated_transcript"),
                record.get("keywords", []),
                record.get("is_alert", False),
                record.get("alert_reason"),
                record.get("location_mentions", []),
                record.get("src_tags", [])
            ))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Store failed for {record.get('call_id')}: {e}")


def get_processed_ids():
    """Get set of already-processed call IDs."""
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT call_id FROM scanner_calls")
            ids = {row[0] for row in cur.fetchall()}
        conn.close()
        return ids
    except Exception as e:
        logger.error(f"Failed to get processed IDs: {e}")
        return set()


def get_recent_calls(hours=24, limit=100):
    """Get recent calls for dashboard."""
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
            cur.execute("""
                SELECT call_id, timestamp, talkgroup, talkgroup_name, category,
                       duration_sec, transcript, annotated_transcript, is_alert, alert_reason, 
                       location_mentions, src_tags
                FROM scanner_calls
                WHERE timestamp > %s AND transcript IS NOT NULL
                ORDER BY timestamp DESC
                LIMIT %s
            """, (cutoff, limit))
            columns = [d[0] for d in cur.description]
            calls = [dict(zip(columns, row)) for row in cur.fetchall()]
        conn.close()
        return calls
    except Exception as e:
        logger.error(f"Failed to get recent calls: {e}")
        return []


def get_stats():
    """Get scanner statistics."""
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM scanner_calls")
            total = cur.fetchone()[0]

            today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0)
            cur.execute("SELECT COUNT(*) FROM scanner_calls WHERE timestamp > %s", (today,))
            today_count = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM scanner_calls WHERE is_alert = TRUE")
            alerts = cur.fetchone()[0]

            cur.execute("""
                SELECT talkgroup_name, alert_reason, timestamp 
                FROM scanner_calls 
                WHERE is_alert = TRUE 
                ORDER BY timestamp DESC LIMIT 1
            """)
            last_alert_row = cur.fetchone()
            last_alert = f"{last_alert_row[0]}: {last_alert_row[1]}" if last_alert_row else None

            cur.execute("""
                SELECT category, COUNT(*) 
                FROM scanner_calls 
                WHERE timestamp > %s
                GROUP BY category
            """, (today,))
            categories = dict(cur.fetchall())

        conn.close()
        return {
            "totalCalls": total,
            "todayCalls": today_count,
            "alertsSent": alerts,
            "lastAlert": last_alert,
            "categories": categories
        }
    except Exception as e:
        logger.error(f"Stats query failed: {e}")
        return {"totalCalls": 0, "todayCalls": 0, "alertsSent": 0, "lastAlert": None}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
    stats = get_stats()
    print(f"Stats: {json.dumps(stats, indent=2, default=str)}")
