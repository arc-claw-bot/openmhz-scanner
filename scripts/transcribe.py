#!/usr/bin/env python3
"""
Whisper-based transcription for scanner audio.
Handles M4A files from OpenMHz. Model size configurable via WHISPER_MODEL env var.
"""

import logging
import os
import re
import subprocess

from config_loader import get_whisper_model

logger = logging.getLogger(__name__)

_model = None


def correct_radio_jargon(text):
    """Post-process transcript to fix common radio jargon misrecognitions."""
    if not text:
        return text
    corrections = [
        (r'\bten four\b', '10-4'),
        (r'\bten 4\b', '10-4'),
        (r'\b10 four\b', '10-4'),
        (r'\bten zero\b', '10-0'),
        (r'\bten oh\b', '10-0'),
        (r'\bten thirty three\b', '10-33'),
        (r'\bten 33\b', '10-33'),
        (r'\bten forty nine\b', '10-49'),
        (r'\bten 49\b', '10-49'),
        (r'\bten fifty four\b', '10-54'),
        (r'\bten 54\b', '10-54'),
        (r'\ben route\b', 'en route'),
        (r'\bon scene\b', 'on scene'),
        (r'\bon location\b', 'on location'),
        (r'\bcopy that\b', 'copy that'),
        (r'\bstand by\b', 'standby'),
        (r'\bstand bye\b', 'standby'),
        (r'\bm v a\b', 'MVA'),
        (r'\bm\.? ?v\.? ?a\.?\b', 'MVA'),
        (r'\bmotor vehicle accident\b', 'MVA'),
        (r'\be m s\b', 'EMS'),
        (r'\be\.? ?m\.? ?s\.?\b', 'EMS'),
        (r'\bc p r\b', 'CPR'),
        (r'\bc\.? ?p\.? ?r\.?\b', 'CPR'),
        (r'\bsignal (\d+)\b', r'Signal \1'),
        (r'\bcode (\d+)\b', r'Code \1'),
        (r'\broute (\d+)\b', r'Route \1'),
        (r'\bstate route\b', 'Route'),
        (r'\binterstate\b', 'I-'),
        (r'\bi dash (\d+)\b', r'I-\1'),
        (r'\bunit (\d+)\b', r'Unit \1'),
        (r'\bcar (\d+)\b', r'Car \1'),
        (r'\bengine (\d+)\b', r'Engine \1'),
        (r'\btruck (\d+)\b', r'Truck \1'),
        (r'\bambulance (\d+)\b', r'Ambulance \1'),
    ]
    corrected = text
    for pattern, replacement in corrections:
        corrected = re.sub(pattern, replacement, corrected, flags=re.IGNORECASE)
    return corrected


def get_model():
    """Lazy-load Whisper model."""
    global _model
    if _model is None:
        import whisper
        model_name = get_whisper_model()
        logger.info(f"Loading Whisper model: {model_name}")
        _model = whisper.load_model(model_name)
    return _model


def convert_m4a_to_wav(m4a_path):
    """Convert M4A to WAV for Whisper (16kHz mono)."""
    wav_path = m4a_path.rsplit('.', 1)[0] + '.wav'
    try:
        result = subprocess.run(
            ["ffmpeg", "-y", "-i", m4a_path, "-ar", "16000", "-ac", "1", wav_path],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0 and os.path.exists(wav_path):
            return wav_path
        logger.error(f"ffmpeg conversion failed: {result.stderr[:200]}")
    except Exception as e:
        logger.error(f"Conversion error: {e}")
    return None


def transcribe_audio(audio_path):
    """Transcribe an audio file using Whisper. Returns transcript string or None."""
    if not os.path.exists(audio_path):
        return None

    wav_path = None
    if audio_path.endswith('.m4a'):
        wav_path = convert_m4a_to_wav(audio_path)
        if not wav_path:
            return None
        audio_path = wav_path

    try:
        model = get_model()
        result = model.transcribe(
            audio_path,
            language="en",
            fp16=False,
            initial_prompt=(
                "Emergency radio traffic. Police fire EMS dispatch. "
                "Units responding, copy that, 10-4, signal, code, en route, "
                "on scene, clear, MVA, structure fire."
            )
        )
        transcript = result.get("text", "").strip()

        # Filter common Whisper hallucinations on short/silent audio
        noise_phrases = [
            "thank you", "thanks for watching", "you", "bye",
            "the end", "subtitles", "subscribe", "like and subscribe"
        ]
        if transcript.lower() in noise_phrases or len(transcript) < 3:
            return None

        return correct_radio_jargon(transcript)

    except Exception as e:
        logger.error(f"Transcription error: {e}")
        return None
    finally:
        if wav_path and os.path.exists(wav_path):
            os.remove(wav_path)


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) > 1:
        transcript = transcribe_audio(sys.argv[1])
        print(f"Transcript: {transcript}")
    else:
        print("Usage: python3 transcribe.py <audio_file>")
