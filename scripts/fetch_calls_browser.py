#!/usr/bin/env python3
"""
Fetch OpenMHz calls via Playwright browser (bypasses Cloudflare).
Uses non-headless mode to pass Cloudflare challenge.

Usage: python3 fetch_calls_browser.py [--count 50] [--system knoxtnp25]
"""

import json
import os
import sys
import argparse
import logging
import time
from datetime import datetime

from config_loader import get_system, load_config

CACHE_DIR = os.environ.get("SCANNER_CACHE_DIR", "/tmp/scanner_cache")

logger = logging.getLogger(__name__)


def fetch_via_playwright(system=None, count=50):
    """Use Playwright to fetch calls, bypassing Cloudflare."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        logger.error("Playwright not installed. Run: pip install playwright && playwright install chromium")
        return None

    if system is None:
        system = get_system()

    config = load_config()
    api_base = config.get("api_base", "https://api.openmhz.com")

    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_file = os.path.join(CACHE_DIR, "calls.json")
    tg_cache = os.path.join(CACHE_DIR, "talkgroups.json")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--window-position=-2000,-2000"]  # Off-screen
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
        )
        page = context.new_page()

        logger.info(f"Loading OpenMHz system {system} to solve Cloudflare challenge...")
        page.goto(f"https://openmhz.com/system/{system}", wait_until="networkidle", timeout=30000)
        time.sleep(3)

        logger.info(f"Fetching {count} calls...")
        calls_resp = page.evaluate(f"""
            async () => {{
                const resp = await fetch('{api_base}/{system}/calls?len={count}');
                return await resp.json();
            }}
        """)

        logger.info("Fetching talkgroups...")
        tg_resp = page.evaluate(f"""
            async () => {{
                const resp = await fetch('{api_base}/{system}/talkgroups');
                return await resp.json();
            }}
        """)

        browser.close()

        if calls_resp and "calls" in calls_resp:
            calls_resp["_fetched_at"] = datetime.utcnow().isoformat()
            with open(cache_file, 'w') as f:
                json.dump(calls_resp, f)
            logger.info(f"Cached {len(calls_resp['calls'])} calls")

        if tg_resp and "talkgroups" in tg_resp:
            with open(tg_cache, 'w') as f:
                json.dump(tg_resp, f)
            logger.info(f"Cached {len(tg_resp['talkgroups'])} talkgroups")

        return calls_resp

    return None


def main():
    parser = argparse.ArgumentParser(description="Fetch OpenMHz calls via browser")
    parser.add_argument("--count", type=int, default=50, help="Number of calls to fetch")
    parser.add_argument("--system", type=str, default=None, help="OpenMHz system short name (overrides config)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    result = fetch_via_playwright(system=args.system, count=args.count)

    if result and "calls" in result:
        print(f"✅ Fetched {len(result['calls'])} calls")
        for c in result['calls'][:5]:
            tg = c.get('talkgroupNum', '?')
            t = c.get('time', '?')
            l = c.get('len', 0)
            print(f"  TG {tg}: {l}s @ {t}")
    else:
        print("❌ Failed to fetch calls")
        sys.exit(1)


if __name__ == "__main__":
    main()
