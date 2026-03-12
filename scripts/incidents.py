#!/usr/bin/env python3
"""
Incident grouping for scanner calls.
Groups related calls into logical incidents based on timing, talkgroups,
content similarity, and cross-agency correlation.
"""

import logging
import re
from datetime import datetime, timedelta, timezone
from collections import defaultdict

logger = logging.getLogger(__name__)

# Cross-agency correlation patterns
CROSS_AGENCY_KEYWORDS = {
    "fire": ["structure fire", "working fire", "smoke", "flames", "building fire", "house fire"],
    "accident": ["mva", "motor vehicle", "accident", "crash", "collision", "vehicle", "rollover"],
    "medical": ["cardiac", "unconscious", "breathing", "medical", "ambulance", "ems", "cpr", "trauma"],
    "rescue": ["water rescue", "search", "missing", "entrapment", "rescue", "trapped"],
    "hazmat": ["hazmat", "gas leak", "chemical", "spill", "evacuation", "hazardous"],
    "violence": ["shooting", "stabbing", "assault", "domestic", "fight", "weapon"],
    "emergency": ["signal 30", "fatality", "doa", "mass casualty", "mci", "disaster"]
}

CATEGORY_MAPPING = {
    "police": "law_enforcement",
    "fire": "fire_rescue",
    "ems": "medical"
}


def extract_locations(transcript):
    """Extract potential location mentions from transcript."""
    if not transcript:
        return []
    locations = []
    text = transcript.lower()
    location_patterns = [
        r'\b(\d+)\s+([\w\s]+?)(?:street|st|road|rd|avenue|ave|lane|ln|drive|dr|boulevard|blvd|highway|hwy)\b',
        r'\broute\s+(\d+[a-z]*)\b',
        r'\bi-?(\d+)\b',
        r'\bmile\s+marker\s+(\d+)\b',
    ]
    for pattern in location_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            if isinstance(match, tuple):
                location = ' '.join(str(m) for m in match if m).strip()
            else:
                location = str(match).strip()
            if location and len(location) > 2:
                locations.append(location)
    return list(set(locations))


def extract_keywords(transcript, keyword_dict=None):
    """Extract incident type keywords from transcript."""
    if not transcript:
        return []
    if keyword_dict is None:
        keyword_dict = CROSS_AGENCY_KEYWORDS
    found_types = []
    text = transcript.lower()
    for incident_type, keywords in keyword_dict.items():
        for keyword in keywords:
            if keyword.lower() in text:
                found_types.append(incident_type)
                break
    return found_types


def calculate_similarity(call1, call2):
    """Calculate similarity score between two calls (0-1)."""
    score = 0.0

    time1 = call1.get("timestamp")
    time2 = call2.get("timestamp")
    if time1 and time2:
        if isinstance(time1, str):
            time1 = datetime.fromisoformat(time1.replace('Z', '+00:00'))
        if isinstance(time2, str):
            time2 = datetime.fromisoformat(time2.replace('Z', '+00:00'))
        time_diff = abs((time1 - time2).total_seconds()) / 60
        if time_diff <= 5:
            score += 0.4
        elif time_diff <= 15:
            score += 0.2
        elif time_diff <= 30:
            score += 0.1

    loc1 = extract_locations(call1.get("transcript", ""))
    loc2 = extract_locations(call2.get("transcript", ""))
    if loc1 and loc2 and set(loc1) & set(loc2):
        score += 0.3

    kw1 = extract_keywords(call1.get("transcript", ""))
    kw2 = extract_keywords(call2.get("transcript", ""))
    if kw1 and kw2 and set(kw1) & set(kw2):
        score += 0.2

    cat1 = call1.get("category", "")
    cat2 = call2.get("category", "")
    if cat1 != cat2 and cat1 in CATEGORY_MAPPING and cat2 in CATEGORY_MAPPING:
        if kw1 and kw2 and set(kw1) & set(kw2):
            score += 0.3

    if call1.get("is_alert") and call2.get("is_alert"):
        score += 0.1

    return min(score, 1.0)


def group_calls_into_incidents(calls, similarity_threshold=0.4):
    """Group calls into incidents using similarity scoring."""
    if not calls:
        return []
    sorted_calls = sorted(calls, key=lambda x: x.get("timestamp", ""))
    incidents = []
    ungrouped = list(sorted_calls)

    while ungrouped:
        seed = ungrouped.pop(0)
        group = [seed]
        i = 0
        while i < len(ungrouped):
            candidate = ungrouped[i]
            max_sim = max(calculate_similarity(c, candidate) for c in group)
            if max_sim >= similarity_threshold:
                group.append(ungrouped.pop(i))
            else:
                i += 1
        incidents.append(create_incident_summary(group))

    return incidents


def create_incident_summary(calls):
    """Create a summary for a group of related calls."""
    if not calls:
        return None
    sorted_calls = sorted(calls, key=lambda x: x.get("timestamp", ""))
    first, last = sorted_calls[0], sorted_calls[-1]

    all_locations, all_keywords = [], []
    all_talkgroups, all_categories = set(), set()
    alert_calls = []

    for call in calls:
        all_locations.extend(extract_locations(call.get("transcript", "")))
        all_keywords.extend(extract_keywords(call.get("transcript", "")))
        all_talkgroups.add(call.get("talkgroup_name", "Unknown"))
        all_categories.add(call.get("category", "other"))
        if call.get("is_alert"):
            alert_calls.append(call)

    loc_counts = defaultdict(int)
    for loc in all_locations:
        loc_counts[loc] += 1
    primary_location = max(loc_counts, key=loc_counts.get) if loc_counts else "Unknown location"

    kw_counts = defaultdict(int)
    for kw in all_keywords:
        kw_counts[kw] += 1
    incident_type = max(kw_counts, key=kw_counts.get) if kw_counts else "general"

    agencies = list(all_categories)
    agency_text = " + ".join(agencies).upper() if len(agencies) > 1 else (agencies[0].upper() if agencies else "MULTI")

    duration_minutes = 0
    if len(calls) > 1:
        st = first.get("timestamp")
        et = last.get("timestamp")
        if st and et:
            if isinstance(st, str):
                st = datetime.fromisoformat(st.replace('Z', '+00:00'))
            if isinstance(et, str):
                et = datetime.fromisoformat(et.replace('Z', '+00:00'))
            duration_minutes = int((et - st).total_seconds() / 60)

    title = f"{agency_text} - {incident_type.title()} at {primary_location}"
    if len(calls) > 1:
        title += f" ({len(calls)} calls, {duration_minutes}min)"

    return {
        "incident_id": f"inc_{first.get('call_id', 'unknown')}",
        "title": title,
        "incident_type": incident_type,
        "primary_location": primary_location,
        "start_time": first.get("timestamp"),
        "end_time": last.get("timestamp") if len(calls) > 1 else first.get("timestamp"),
        "duration_minutes": duration_minutes,
        "call_count": len(calls),
        "agencies": list(all_categories),
        "talkgroups": list(all_talkgroups),
        "is_alert": len(alert_calls) > 0,
        "alert_priority": "high" if any(c.get("priority") == "high" for c in alert_calls) else ("medium" if alert_calls else None),
        "calls": calls,
        "locations": list(set(all_locations)),
        "keywords": list(set(all_keywords))
    }


def get_incident_timeline(incidents, hours=24):
    """Get a timeline view of incidents for the dashboard."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    timeline = []
    for inc in incidents:
        st = inc.get("start_time")
        if isinstance(st, str):
            st = datetime.fromisoformat(st.replace('Z', '+00:00'))
        if st and st >= cutoff:
            timeline.append({
                "time": inc["start_time"],
                "title": inc["title"],
                "type": inc["incident_type"],
                "location": inc["primary_location"],
                "agencies": inc["agencies"],
                "call_count": inc["call_count"],
                "duration": inc["duration_minutes"],
                "is_alert": inc["is_alert"],
                "incident_id": inc["incident_id"]
            })
    timeline.sort(key=lambda x: x["time"], reverse=True)
    return timeline
