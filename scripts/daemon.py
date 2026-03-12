#!/usr/bin/env python3
"""
Scanner Daemon — Continuous polling of OpenMHz.
Runs the pipeline every 60 seconds, updates the dashboard in real-time.
"""

import logging
import signal
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from run_pipeline import run_pipeline

POLL_INTERVAL = int(__import__('os').environ.get("SCANNER_POLL_INTERVAL", "60"))
ERROR_BACKOFF = 120
MAX_CONSECUTIVE_ERRORS = 5

logger = logging.getLogger("scanner-daemon")
running = True


def handle_signal(signum, frame):
    global running
    logger.info(f"Received signal {signum}, shutting down gracefully...")
    running = False


def main():
    global running

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("/tmp/scanner_daemon.log", mode='a')
        ]
    )

    logger.info("🤖📡 Scanner daemon starting...")
    logger.info(f"Poll interval: {POLL_INTERVAL}s, error backoff: {ERROR_BACKOFF}s")

    consecutive_errors = 0
    total_runs = 0
    total_calls = 0
    total_alerts = 0

    while running:
        try:
            result = run_pipeline(fetch_new=True, max_calls=50)
            total_runs += 1
            new = result.get("new_processed", 0)
            alerts = result.get("alerts", 0)
            duration = result.get("duration", 0)
            total_calls += new
            total_alerts += alerts

            if new > 0 or alerts > 0:
                logger.info(f"Run #{total_runs}: {new} new calls, {alerts} alerts ({duration}s)")
            else:
                logger.debug(f"Run #{total_runs}: no new calls ({duration}s)")

            for alert in result.get("alert_details", []):
                logger.warning(f"🚨 ALERT [{alert['talkgroup']}] {alert['reason']}: {alert['text']}")

            consecutive_errors = 0
            for _ in range(POLL_INTERVAL):
                if not running:
                    break
                time.sleep(1)

        except KeyboardInterrupt:
            running = False
        except Exception as e:
            consecutive_errors += 1
            logger.error(f"Pipeline error (#{consecutive_errors}): {e}")
            logger.debug(traceback.format_exc())
            wait = ERROR_BACKOFF * 2 if consecutive_errors >= MAX_CONSECUTIVE_ERRORS else ERROR_BACKOFF
            if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                logger.critical(f"Too many consecutive errors ({consecutive_errors}), backing off longer...")
            for _ in range(wait):
                if not running:
                    break
                time.sleep(1)

    logger.info(f"Scanner daemon stopped. Total: {total_runs} runs, {total_calls} calls, {total_alerts} alerts")


if __name__ == "__main__":
    main()
