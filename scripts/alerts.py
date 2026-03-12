#!/usr/bin/env python3
"""
Alert detection for scanner calls.
Checks transcripts for configurable high-priority keywords, location mentions,
and emergency radio code patterns. Includes coherence scoring to filter
Whisper hallucinations.
"""

import json
import re
import logging

from config_loader import load_config

logger = logging.getLogger(__name__)

# Common English words for coherence checking
COMMON_WORDS = {
    'the', 'and', 'to', 'of', 'a', 'in', 'for', 'is', 'on', 'that', 'by', 'this', 'with',
    'i', 'you', 'it', 'not', 'or', 'be', 'are', 'from', 'at', 'as', 'your', 'all', 'any',
    'can', 'had', 'her', 'was', 'one', 'our', 'out', 'day', 'get', 'has', 'him', 'his', 'how',
    'man', 'new', 'now', 'old', 'see', 'two', 'way', 'who', 'boy', 'did', 'its', 'let', 'put',
    'say', 'she', 'too', 'use', 'unit', 'car', 'route', 'road', 'street', 'fire', 'police', 'ems'
}


def calculate_coherence_score(text):
    """Calculate coherence score (0-1). Higher = more coherent / less hallucination."""
    if not text or len(text) < 5:
        return 0.0
    words = re.findall(r'\b\w+\b', text.lower())
    if not words:
        return 0.0
    real_words = sum(1 for w in words if w in COMMON_WORDS or len(w) >= 4)
    word_ratio = real_words / len(words)
    length_penalty = min(len(text) / 20, 1.0)
    garbled_patterns = [
        r'\b\w*([aeiou])\1{2,}\w*\b',
        r'\b\w*([bcdfghjklmnpqrstvwxyz])\1{3,}\w*\b',
        r'\b\w{10,}\b'
    ]
    garbled_count = sum(len(re.findall(p, text, re.IGNORECASE)) for p in garbled_patterns)
    garbled_penalty = max(0, 1 - (garbled_count * 0.2))
    return word_ratio * length_penalty * garbled_penalty


def check_keyword_context(text, keyword, context_window=10):
    """Check if a keyword appears in plausible context (not hallucination)."""
    pattern = r'\b' + re.escape(keyword.lower()) + r'\b'
    matches = list(re.finditer(pattern, text.lower()))
    if not matches:
        return False
    for match in matches:
        start = max(0, match.start() - context_window)
        end = min(len(text), match.end() + context_window)
        context_words = re.findall(r'\b\w+\b', text[start:end].lower())
        real = sum(1 for w in context_words if w in COMMON_WORDS)
        if context_words and real / len(context_words) >= 0.3:
            return True
    return False


def get_multi_word_matches(text, keywords):
    """Get multi-word keyword matches (more reliable than single words)."""
    text_lower = text.lower()
    return [kw for kw in keywords if ' ' in kw and kw.lower() in text_lower]


def check_alerts(transcript, talkgroup_num, config=None):
    """
    Check a transcript for alert conditions.

    Returns:
        dict: is_alert, priority, reason, keywords, locations
    """
    if not transcript:
        return {"is_alert": False, "priority": None, "reason": None, "keywords": [], "locations": []}

    if config is None:
        config = load_config()

    alert_keywords = config.get("alert_keywords", {})
    location_tgs = config.get("location_talkgroups", [])
    priority_tgs = config.get("priority_talkgroups", [])

    # Coherence filter
    coherence = calculate_coherence_score(transcript)
    if coherence < 0.3:
        logger.debug(f"Low coherence ({coherence:.2f}): {transcript[:50]}")
        return {"is_alert": False, "priority": None, "reason": "Low coherence", "keywords": [], "locations": []}

    text = transcript.lower()
    found_keywords = []
    found_locations = []
    priority = None
    reasons = []

    all_keywords = alert_keywords.get("high", []) + alert_keywords.get("medium", [])
    multi_word_matches = get_multi_word_matches(transcript, all_keywords)

    # High-priority keywords
    for kw in alert_keywords.get("high", []):
        if kw.lower() in text:
            if ' ' not in kw and not check_keyword_context(transcript, kw):
                continue
            found_keywords.append(kw)
            if kw in multi_word_matches or ' ' in kw:
                priority = "high"
                reasons.append(f"High: {kw}")
            else:
                priority = "medium"
                reasons.append(f"High (context): {kw}")

    # Medium-priority keywords
    for kw in alert_keywords.get("medium", []):
        if kw.lower() in text:
            if ' ' not in kw and not check_keyword_context(transcript, kw):
                continue
            found_keywords.append(kw)
            if not priority:
                priority = "medium"
            reasons.append(f"Medium: {kw}")

    # Location keywords
    for loc in alert_keywords.get("location", []):
        if loc.lower() in text:
            found_locations.append(loc)
            if not priority:
                priority = "medium"
            reasons.append(f"Location: {loc}")

    # Location talkgroups
    tg = int(talkgroup_num) if talkgroup_num else 0
    if tg in location_tgs:
        if not priority:
            priority = "location"
        reasons.append(f"Location talkgroup ({tg})")

    # Priority talkgroup boost
    if tg in priority_tgs and found_keywords:
        priority = "high"

    # Emergency radio code patterns
    emergency_patterns = [
        r'\b10-?33\b',       # Emergency, clear channel
        r'\bsignal ?\d+\b',  # Signal codes
        r'\bcode ?3\b',      # Lights and sirens
        r'\bmayday\b',
        r'\b10-?0\b',        # Officer down
    ]
    for pattern in emergency_patterns:
        if re.search(pattern, text):
            found_keywords.append(f"radio code: {pattern}")
            priority = "high"
            reasons.append("Emergency code detected")
            break

    is_alert = priority is not None
    reason = "; ".join(reasons) if reasons else None

    return {
        "is_alert": is_alert,
        "priority": priority,
        "reason": reason,
        "keywords": found_keywords,
        "locations": found_locations
    }


def format_alert_message(record):
    """Format an alert record for notification."""
    tg = record.get("talkgroup_name", "Unknown")
    cat = record.get("category", "").upper()
    reason = record.get("alert_reason", "Alert")
    transcript = record.get("transcript", "No transcript")
    ts = record.get("timestamp", "")

    time_str = ""
    if ts:
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            time_str = dt.strftime("%I:%M %p")
        except Exception:
            time_str = str(ts)

    emoji = {"fire": "🔥", "ems": "🚑", "police": "🚔"}.get(record.get("category"), "📻")

    msg = f"{emoji} Scanner Alert — {cat}\n"
    msg += f"📡 {tg} • {time_str}\n"
    msg += f"⚠️ {reason}\n\n"
    msg += f'"{transcript[:200]}"'
    return msg


if __name__ == "__main__":
    test_cases = [
        ("Structure fire reported at 123 Main Street", "3001"),
        ("Unit 45 responding to MVA with injuries on Route 17", "1001"),
        ("Cardiac arrest, CPR in progress", "4001"),
        ("10-4, car 3 copy", "1002"),
    ]
    for text, tg in test_cases:
        result = check_alerts(text, tg)
        status = "🚨" if result["is_alert"] else "✅"
        print(f"{status} TG {tg}: {text[:50]}...")
        if result["is_alert"]:
            print(f"   Priority: {result['priority']}, Reason: {result['reason']}")
