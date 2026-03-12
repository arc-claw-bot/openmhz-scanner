#!/usr/bin/env python3
"""
Radio codes decoder for police/fire/EMS.
Provides 10-codes, signal codes, fire/EMS codes, and common radio jargon
with inline transcript annotation.
"""

import re
import logging

logger = logging.getLogger(__name__)

# Standard 10-codes (widely used across US jurisdictions)
TEN_CODES = {
    "10-0": "Officer down / Officer in trouble",
    "10-1": "Unable to copy - change location",
    "10-2": "Signal good",
    "10-3": "Stop transmitting",
    "10-4": "Acknowledgment (OK)",
    "10-5": "Relay message",
    "10-6": "Busy - stand by unless urgent",
    "10-7": "Out of service",
    "10-8": "In service",
    "10-9": "Repeat message",
    "10-10": "Fight in progress",
    "10-13": "Weather/road report",
    "10-16": "Domestic problem",
    "10-17": "Meet complainant",
    "10-19": "Return to station",
    "10-20": "Location",
    "10-21": "Call by telephone",
    "10-23": "Arrived at scene",
    "10-24": "Assignment completed",
    "10-26": "Detaining subject",
    "10-27": "Drivers license information",
    "10-28": "Vehicle registration information",
    "10-29": "Check for wanted",
    "10-31": "Crime in progress",
    "10-32": "Man with gun",
    "10-33": "Emergency",
    "10-34": "Riot",
    "10-35": "Major crime alert",
    "10-37": "Suspicious vehicle",
    "10-39": "Urgent - use light, siren",
    "10-40": "Silent run - no light, siren",
    "10-41": "Beginning tour of duty",
    "10-42": "Ending tour of duty",
    "10-45": "Dead body",
    "10-50": "Accident (F-fatal, PI-personal injury, PD-property damage)",
    "10-52": "Ambulance needed",
    "10-55": "Intoxicated driver",
    "10-57": "Hit and run",
    "10-70": "Fire",
    "10-76": "En route",
    "10-78": "Need assistance",
    "10-79": "Notify coroner",
    "10-80": "Chase in progress",
    "10-89": "Bomb threat",
    "10-90": "Bank alarm",
    "10-95": "Prisoner/subject in custody",
    "10-99": "Officer needs help"
}

# Signal codes (common usage)
SIGNAL_CODES = {
    "Signal 0": "Officer in trouble",
    "Signal 1": "Robbery in progress",
    "Signal 3": "Emergency - lights and siren",
    "Signal 7": "Ambulance case",
    "Signal 8": "Fire",
    "Signal 9": "Accident",
    "Signal 10": "Investigate",
    "Signal 13": "Major emergency",
    "Signal 20": "Accident with injuries",
    "Signal 30": "Officer down/fatality"
}

# Fire/EMS codes
FIRE_EMS_CODES = {
    "Code 1": "Non-emergency response",
    "Code 2": "Urgent response - no lights/siren",
    "Code 3": "Emergency response - lights and siren",
    "Working Fire": "Confirmed structure fire",
    "All Hands Working": "All responding units working the fire",
    "2nd Alarm": "Second alarm fire",
    "3rd Alarm": "Third alarm fire",
    "Mutual Aid": "Requesting assistance from other departments",
    "Fast Team": "Firefighter Assist and Search Team",
    "RIT": "Rapid Intervention Team",
    "Mayday": "Firefighter in distress",
    "Evacuation": "All personnel evacuate building",
    "PAR": "Personnel Accountability Report",
    "Under Control": "Fire is under control",
    "MCI": "Mass Casualty Incident",
    "Trauma Alert": "Major trauma patient"
}

# Common radio abbreviations
RADIO_TERMS = {
    "MVA": "Motor vehicle accident",
    "SOB": "Shortness of breath",
    "DOA": "Dead on arrival",
    "CPR": "Cardiopulmonary resuscitation",
    "ALS": "Advanced Life Support",
    "BLS": "Basic Life Support",
    "EDP": "Emotionally disturbed person",
    "DWI": "Driving while intoxicated",
    "UTL": "Unable to locate",
    "GOA": "Gone on arrival",
}


def decode_code(code):
    """Decode a specific radio code. Returns meaning string or None."""
    code_upper = code.upper().strip()
    if code_upper in TEN_CODES:
        return TEN_CODES[code_upper]
    if code_upper in SIGNAL_CODES:
        return SIGNAL_CODES[code_upper]
    if code_upper in FIRE_EMS_CODES:
        return FIRE_EMS_CODES[code_upper]
    code_lower = code.lower()
    for term, meaning in RADIO_TERMS.items():
        if term.lower() == code_lower:
            return meaning
    return None


def annotate_transcript(text):
    """Annotate a transcript with inline code explanations in [brackets]."""
    if not text:
        return text

    annotated = text

    # Pattern-based code replacement
    patterns = [
        (r'\b(10-\d{1,2})\b', TEN_CODES),
        (r'\b(Signal \d{1,2})\b', SIGNAL_CODES),
        (r'\b(Code [1-3])\b', FIRE_EMS_CODES),
    ]

    for pattern, code_dict in patterns:
        def replace_code(match, cd=code_dict):
            code = match.group(1)
            meaning = cd.get(code)
            return f"{code} [{meaning}]" if meaning else code
        annotated = re.sub(pattern, replace_code, annotated, flags=re.IGNORECASE)

    # Fire/EMS term replacements
    fire_ems_replacements = [
        (r'\bWorking Fire\b', "Working Fire [Confirmed structure fire]"),
        (r'\bMutual Aid\b', "Mutual Aid [Requesting assistance from other departments]"),
        (r'\bMayday\b', "Mayday [Firefighter in distress]"),
        (r'\bMCI\b', "MCI [Mass Casualty Incident]"),
        (r'\bAll Hands Working\b', "All Hands Working [All responding units working the fire]"),
        (r'\bUnder Control\b', "Under Control [Fire is under control]"),
        (r'\bFast Team\b', "Fast Team [Firefighter Assist and Search Team]"),
        (r'\bRIT\b', "RIT [Rapid Intervention Team]"),
    ]
    for pattern, replacement in fire_ems_replacements:
        annotated = re.sub(pattern, replacement, annotated, flags=re.IGNORECASE)

    # Common abbreviations
    abbrev_replacements = [
        (r'\bMVA\b', "MVA [Motor vehicle accident]"),
        (r'\bSOB\b', "SOB [Shortness of breath]"),
        (r'\bDOA\b', "DOA [Dead on arrival]"),
        (r'\bCPR\b', "CPR [Cardiopulmonary resuscitation]"),
        (r'\bEDP\b', "EDP [Emotionally disturbed person]"),
        (r'\bDWI\b', "DWI [Driving while intoxicated]"),
        (r'\bUTL\b', "UTL [Unable to locate]"),
        (r'\bGOA\b', "GOA [Gone on arrival]"),
        (r'\bALS\b', "ALS [Advanced Life Support]"),
        (r'\bBLS\b', "BLS [Basic Life Support]"),
    ]
    for pattern, replacement in abbrev_replacements:
        annotated = re.sub(pattern, replacement, annotated, flags=re.IGNORECASE)

    return annotated


if __name__ == "__main__":
    test_transcripts = [
        "Unit 12, 10-4 responding to MVA on Route 17",
        "Car 3 en route to Signal 7 at 123 Main Street",
        "Engine 45, Code 3 response to Working Fire",
        "10-33, all units clear the air, Signal 30 on I-84",
        "Mayday, mayday, RIT to second floor now",
    ]
    print("🔥 Radio Codes Decoder Test")
    print("=" * 50)
    for i, t in enumerate(test_transcripts, 1):
        print(f"\n{i}. Original: {t}")
        print(f"   Decoded:  {annotate_transcript(t)}")
