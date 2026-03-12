#!/usr/bin/env python3
"""
OpenMHz API client.

The OpenMHz API is behind Cloudflare, so direct requests get 403.
Audio files on media2.openmhz.com are directly accessible.

Strategy:
  1. Try osascript/curl to fetch call list (may bypass Cloudflare transiently)
  2. Fall back to cached calls file (refreshed by fetch_calls_browser.py)
  3. Download audio directly from media2.openmhz.com (no auth needed)
"""

import json
import logging
import os
import subprocess
import time
from pathlib import Path

from config_loader import get_system, load_config

CACHE_DIR = os.environ.get("SCANNER_CACHE_DIR", "/tmp/scanner_cache")
AUDIO_DIR = os.environ.get("SCANNER_AUDIO_DIR", "/tmp/scanner_audio")

logger = logging.getLogger(__name__)


def _cache_file():
    return os.path.join(CACHE_DIR, "calls.json")


def ensure_dirs():
    os.makedirs(CACHE_DIR, exist_ok=True)
    os.makedirs(AUDIO_DIR, exist_ok=True)


def fetch_calls_via_osascript(count=50):
    """Fetch calls using osascript/curl. Falls back to cached file."""
    ensure_dirs()
    config = load_config()
    system = get_system()
    api_base = config.get("api_base", "https://api.openmhz.com")
    url = f"{api_base}/{system}/calls?len={count}"

    # Method 1: osascript (macOS only — uses system network stack)
    try:
        osa_script = (
            f'do shell script "curl -s -m 15 '
            f"-H 'User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            f"AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36' "
            f"-H 'Accept: application/json' "
            f"-H 'Referer: https://www.openmhz.com/' "
            f"'{url}'\""
        )
        result = subprocess.run(
            ["osascript", "-e", osa_script],
            capture_output=True, text=True, timeout=20
        )
        if result.returncode == 0 and result.stdout.strip():
            data = json.loads(result.stdout.strip())
            if "calls" in data:
                with open(_cache_file(), 'w') as f:
                    json.dump(data, f)
                logger.info(f"Fetched {len(data['calls'])} calls via osascript")
                return data["calls"]
    except Exception as e:
        logger.debug(f"osascript fetch failed: {e}")

    # Method 2: plain curl
    try:
        result = subprocess.run(
            ["curl", "-s", "-m", "15",
             "-H", "User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
             "-H", "Accept: application/json",
             "-H", "Referer: https://www.openmhz.com/",
             url],
            capture_output=True, text=True, timeout=20
        )
        if result.returncode == 0:
            data = json.loads(result.stdout)
            if "calls" in data:
                with open(_cache_file(), 'w') as f:
                    json.dump(data, f)
                logger.info(f"Fetched {len(data['calls'])} calls via curl")
                return data["calls"]
    except Exception as e:
        logger.debug(f"Curl fetch failed: {e}")

    return load_cached_calls()


def load_cached_calls():
    """Load calls from the cache file."""
    cf = _cache_file()
    if not os.path.exists(cf):
        logger.warning("No cached calls file found")
        return []
    try:
        age = time.time() - os.path.getmtime(cf)
        if age > 600:
            logger.warning(f"Cache is {age:.0f}s old (stale)")
        with open(cf) as f:
            data = json.load(f)
        calls = data.get("calls", [])
        logger.info(f"Loaded {len(calls)} calls from cache (age: {age:.0f}s)")
        return calls
    except Exception as e:
        logger.error(f"Failed to load cache: {e}")
        return []


def download_audio(url, call_id):
    """Download audio from media2.openmhz.com (direct, no Cloudflare)."""
    ensure_dirs()
    ext = ".m4a" if url.endswith(".m4a") else ".wav"
    output_path = os.path.join(AUDIO_DIR, f"{call_id}{ext}")
    if os.path.exists(output_path):
        return output_path
    try:
        result = subprocess.run(
            ["curl", "-s", "-m", "30", "-o", output_path, url],
            capture_output=True, text=True, timeout=35
        )
        if result.returncode == 0 and os.path.exists(output_path):
            size = os.path.getsize(output_path)
            if size > 500:
                logger.debug(f"Downloaded {size} bytes: {call_id}")
                return output_path
            os.remove(output_path)
    except Exception as e:
        logger.error(f"Download failed for {call_id}: {e}")
        if os.path.exists(output_path):
            os.remove(output_path)
    return None


def cleanup_audio(older_than_hours=2):
    """Remove audio files older than N hours."""
    if not os.path.exists(AUDIO_DIR):
        return
    cutoff = time.time() - (older_than_hours * 3600)
    removed = 0
    for f in os.listdir(AUDIO_DIR):
        path = os.path.join(AUDIO_DIR, f)
        if os.path.getmtime(path) < cutoff:
            os.remove(path)
            removed += 1
    if removed:
        logger.info(f"Cleaned up {removed} old audio files")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    calls = fetch_calls_via_osascript(10)
    print(f"Got {len(calls)} calls")
    for c in calls[:3]:
        print(f"  TG {c['talkgroupNum']}: {c['len']}s @ {c['time']}")
