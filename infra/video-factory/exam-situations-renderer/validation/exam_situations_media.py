"""Readback for exam-situation trials: full decoded audio and every measured frame.

The AAC output is compared to the decoded approved WAV/MP3 at 48 kHz from zero;
no correlation search or stretching can disguise trimming or speed changes.
"""
import array
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import exam_situations as ex

PCT = re.compile(r"\d+\s?%")


def duration(path):
    """Native-rate sample count of the fully decoded first audio stream."""
    data = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], timeout=30))
    streams = [s for s in data["streams"] if s["codec_type"] == "audio"]
    if len(streams) != 1:
        raise ValueError("exsit_audio_stream")
    rate, channels = int(streams[0]["sample_rate"]), int(streams[0]["channels"])
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0",
        "-c:a", "pcm_s16le", "-f", "s16le", "-"], check=True, capture_output=True, timeout=120).stdout
    if not raw or len(raw) % (2 * channels):
        raise ValueError("exsit_audio_decode")
    samples = len(raw) // (2 * channels)
    return {"seconds": samples / rate, "samples": samples, "sample_rate": rate, "channels": channels}


def pcm(path):
    data = subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "48000", "-f", "s16le", "-"], timeout=240)
    out = array.array("h"); out.frombytes(data)
    return out


def waveform_metrics(reference, actual):
    if len(actual) < len(reference) or not reference:
        raise ValueError("exsit_audio_truncated")
    dot = sum(a * b for a, b in zip(reference, actual))
    energy = sum(a * a for a in reference)
    actual_energy = sum(b * b for b in actual[:len(reference)])
    if not energy or not actual_energy:
        raise ValueError("exsit_empty_waveform")
    similarity = dot / math.sqrt(energy * actual_energy)
    gain = math.sqrt(actual_energy / energy)
    error = math.sqrt(sum((a - b) ** 2 for a, b in zip(reference, actual)) / energy)
    if similarity < .99 or not .95 <= gain <= 1.05 or error > .15:
        raise ValueError("exsit_audio_waveform_mismatch")
    return {"similarity": round(similarity, 6), "gain": round(gain, 6), "relative_error": round(error, 6),
        "reference_samples": len(reference), "actual_samples": len(actual), "sample_rate": 48000, "comparison_start_ms": 0}


def display(text):
    return text.replace("Kájló", "Kylo").replace("Gőte", "Goethe")


def _inside(r, box):
    return box["left"] - .5 <= r["left"] < r["right"] <= box["right"] + .5 and box["top"] - .5 <= r["top"] < r["bottom"] <= box["bottom"] + .5


def _hit(a, b):
    return a["left"] < b["right"] - .5 and a["right"] > b["left"] + .5 and a["top"] < b["bottom"] - .5 and a["bottom"] > b["top"] + .5


def check_frame(row, frame, video):
    """Every rule for one measured frame; returns the list of failure codes."""
    t = video["timeline"]
    exam = video["exam"]
    regions = {"title": ex.TITLE_REGION, "task": t["task_region"], "caption": t["caption_region"]}
    codes = []
    records = row.get("records")
    if not isinstance(records, list) or not any(r.get("kind") == "text" for r in records):
        return ["exsit_layout_empty"]
    for r in records:
        vals = [r.get(k) for k in ("left", "right", "top", "bottom")]
        if any(type(n) not in (int, float) or not math.isfinite(n) for n in vals):
            return ["exsit_layout_bounds_missing"]
        if not _inside(r, ex.SAFE):
            codes.append("exsit_unsafe_bounds")
        elif r.get("role") not in regions or not _inside(r, regions[r["role"]]):
            codes.append("exsit_region_violation")
    texts = [r for r in records if r.get("kind") == "text"]
    objects = [r for r in records if r.get("kind") == "object"]
    if any(_hit(a, b) for a in texts for b in objects):
        codes.append("exsit_text_object_overlap")
    if any(_hit(a, b) for i, a in enumerate(texts) for b in texts[i + 1:]):
        codes.append("exsit_text_overlap")
    strings = [r.get("text", "") for r in texts]
    joined = "\n".join(strings)
    if any(word in joined for word in ex.FORBIDDEN[exam]):
        codes.append("exsit_unverified_claim")
    if PCT.search(joined) and ex.PRACTICE_LABEL not in strings:
        codes.append("exsit_percentage_without_practice_label")
    o = t["outro"]
    ms = frame * 1000 / 30
    sub = next((s for s in t["subtitles"] if s["start_ms"] <= ms < s["end_ms"]), None)
    if frame < o["gold_start_frame"]:
        title = [r.get("text") for r in texts if r.get("role") == "title"]
        if not title or title[0] != {"ielts": "IELTS Writing Task 2", "goethe-b2": "Goethe B2", "toefl": "TOEFL szóbeli"}[exam]:
            codes.append("exsit_exam_title_missing")
        if sub and display(sub["text"]) not in [r.get("text") for r in texts if r.get("role") == "caption"]:
            codes.append("exsit_caption_missing")
    elif frame < o["black_start_frame"]:
        if ex.CTA not in strings:
            codes.append("exsit_gold_cta_missing")
        if sub and display(sub["text"]) not in strings:
            codes.append("exsit_caption_missing")
    elif not set(ex.OUTRO_TEXTS) <= set(strings):
        codes.append("exsit_outro_missing")
    if any("Gőte" in s or "Kájló" in s for s in strings):
        codes.append("exsit_pronunciation_spelling_shown")
    return codes


def verify_layout(path, video):
    if Path(path).is_symlink():
        raise ValueError("exsit_unsafe_layout")
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    lens = video["timeline"]["sceneFrames"]
    if len(rows) != sum(lens):
        raise ValueError("exsit_layout_frames_missing")
    offset, scene = 0, 0
    for frame, row in enumerate(rows):
        while frame >= offset + lens[scene]:
            offset += lens[scene]; scene += 1
        if row.get("frame") != frame or row.get("exam") != video["exam"] or row.get("scene") != scene:
            raise ValueError("exsit_layout_frame_mismatch")
        codes = check_frame(row, frame, video)
        if codes:
            raise ValueError(codes[0])
    return {"frames": len(rows), "all_frames_checked": True, "safe_zone": ex.SAFE,
        "layout_sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest()}


def verify(output, audio, layout, video):
    reference = pcm(audio)
    actual = pcm(output)
    t = video["timeline"]
    if abs(len(actual) / 48 - t["duration_ms"]) > 100 or len(actual) - len(reference) < 48000 * 2.9:
        raise ValueError("exsit_full_audio_hold_required")
    return {"waveform": waveform_metrics(reference, actual), "layout": verify_layout(layout, video), "tight_cut": False,
        "original_audio_sha256": hashlib.sha256(Path(audio).read_bytes()).hexdigest()}


if __name__ == "__main__":
    if sys.argv[1] == "duration":
        print(json.dumps(duration(sys.argv[2])))
    elif sys.argv[1] == "verify":
        video = json.loads(Path(sys.argv[5]).read_text())["video"]
        print(json.dumps(verify(sys.argv[2], sys.argv[3], sys.argv[4], video)))
    else:
        raise SystemExit(2)
