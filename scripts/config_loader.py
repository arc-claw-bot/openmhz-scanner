#!/usr/bin/env python3
"""
Configuration loader for OpenMHz Scanner.
Reads config from file path (env SCANNER_CONFIG) or defaults.
"""

import json
import os
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
DEFAULT_CONFIG_PATH = SCRIPT_DIR.parent / "config.json"


def get_config_path():
    """Resolve config file path from env or default."""
    return Path(os.environ.get("SCANNER_CONFIG", str(DEFAULT_CONFIG_PATH)))


def load_config():
    """Load scanner configuration from JSON file."""
    config_path = get_config_path()
    if not config_path.exists():
        raise FileNotFoundError(
            f"Config not found: {config_path}\n"
            f"Copy references/config-example.json to config.json and customize it."
        )
    with open(config_path) as f:
        return json.load(f)


def get_system():
    """Get the OpenMHz system short name."""
    return os.environ.get("OPENMHZ_SYSTEM") or load_config()["system"]


def get_db_name():
    """Get the PostgreSQL database name."""
    return os.environ.get("SCANNER_DB_NAME", "scanner_db")


def get_db_host():
    """Get the PostgreSQL host."""
    return os.environ.get("SCANNER_DB_HOST", "localhost")


def get_dashboard_path():
    """Get the dashboard JSON output path."""
    default = str(SCRIPT_DIR.parent / "dashboard" / "scanner.json")
    return Path(os.environ.get("SCANNER_DASHBOARD_FILE", default))


def get_whisper_model():
    """Get the Whisper model name."""
    return os.environ.get("WHISPER_MODEL", "small")
