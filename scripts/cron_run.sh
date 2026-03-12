#!/bin/bash
# OpenMHz Scanner Pipeline Cron Runner
# 1. Refresh calls cache via Playwright browser
# 2. Run transcription pipeline
# 3. Update dashboard

set -e
cd "$(dirname "$0")"

# Config path — set SCANNER_CONFIG env var or use default
export SCANNER_CONFIG="${SCANNER_CONFIG:-$(dirname "$0")/../config.json}"

echo "$(date): Starting scanner pipeline..."

# Step 1: Fetch fresh calls via browser (bypasses Cloudflare)
echo "Fetching calls from OpenMHz..."
python3 fetch_calls_browser.py --count 50 2>&1 || {
    echo "Browser fetch failed, using cached data"
}

# Step 2: Run the transcription pipeline
echo "Running transcription pipeline..."
python3 run_pipeline.py 2>&1

echo "$(date): Scanner pipeline complete"
