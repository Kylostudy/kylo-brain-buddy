"""v2 readback for school-situation trials: full decoded audio and every measured frame.

Adds the readable-crop gate (school_screen_text_too_small) and the clean gold outro
gate (school_outro_duplicate_text); v1 media verification stays unchanged.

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

import school_situations_v2 as ex

PCT = re.compile(r"\d+\s?%")


def duration(path):
    """Native-rate sample count of the fully decoded first audio stream."""
    data = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], timeout=30))
    streams = [s for s in data["streams"] if s["codec_type"] == "audio"]
    if len(streams) != 1:
        raise ValueError("school_audio_stream")
    rate, channels = int(streams[0]["sample_rate"]), int(streams[0]["channels"])
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0",
        "-c:a", "pcm_s16le", "-f", "s16le", "-"], check=True, capture_output=True, timeout=120).stdout
    if not raw or len(raw) % (2 * channels):
        raise ValueError("school_audio_decode")
    samples = len(raw) // (2 * channels)
    return {"seconds": samples / rate, "samples": samples, "sample_rate": rate, "channels": channels}


def pcm(path):
    data = subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "48000", "-f", "s16le", "-"], timeout=240)
    out = array.array("h"); out.frombytes(data)
    return out


def waveform_metrics(reference, actual):
    if len(actual) < len(reference) or not reference:
        raise ValueError("school_audio_truncated")
    dot = sum(a * b for a, b in zip(reference, actual))
    energy = sum(a * a for a in reference)
    actual_energy = sum(b * b for b in actual[:len(reference)])
    if not energy or not actual_energy:
        raise ValueError("school_empty_waveform")
    similarity = dot / math.sqrt(energy * actual_energy)
    gain = math.sqrt(actual_energy / energy)
    error = math.sqrt(sum((a - b) ** 2 for a, b in zip(reference, actual)) / energy)
    if similarity < .99 or not .95 <= gain <= 1.05 or error > .15:
        raise ValueError("school_audio_waveform_mismatch")
    return {"similarity": round(similarity, 6), "gain": round(gain, 6), "relative_error": round(error, 6),
        "reference_samples": len(reference), "actual_samples": len(actual), "sample_rate": 48000, "comparison_start_ms": 0}


def display(text):
    return text.replace("Kájló", "Kylo").replace("zéhá", "ZH").replace("Lopitál", "L'Hospital")


def _inside(r, box):
    return box["left"] - .5 <= r["left"] < r["right"] <= box["right"] + .5 and box["top"] - .5 <= r["top"] < r["bottom"] <= box["bottom"] + .5


def _hit(a, b):
    return a["left"] < b["right"] - .5 and a["right"] > b["left"] + .5 and a["top"] < b["bottom"] - .5 and a["bottom"] > b["top"] + .5


def check_frame(row, frame, video):
    """Every rule for one measured frame; returns the list of failure codes."""
    t = video["timeline"]
    topic = video["topic"]
    spec = ex.APPROVED["topics"][topic]
    screens = {s["asset"]: s for s in spec["screens"]}
    regions = {"title": ex.TITLE_REGION, "task": t["task_region"], "caption": t["caption_region"]}
    codes = []
    records = row.get("records")
    if not isinstance(records, list) or not any(r.get("kind") == "text" for r in records):
        return ["school_layout_empty"]
    for r in records:
        vals = [r.get(k) for k in ("left", "right", "top", "bottom")]
        if any(type(n) not in (int, float) or not math.isfinite(n) for n in vals):
            return ["school_layout_bounds_missing"]
        if not _inside(r, ex.SAFE):
            codes.append("school_unsafe_bounds")
        elif r.get("role") not in regions or not _inside(r, regions[r["role"]]):
            codes.append("school_region_violation")
    texts = [r for r in records if r.get("kind") == "text"]
    objects = [r for r in records if r.get("kind") == "object"]
    images = [r for r in records if r.get("kind") == "image"]
    if any(r.get("src") not in screens or r.get("role") != "task" for r in images):
        codes.append("school_unapproved_screen")
    for r in images:
        s = screens.get(r.get("src"))
        if s and s["source_text_px"] * (r["right"] - r["left"]) / s["width"] < ex.MIN_TEXT_PX - .01:
            codes.append("school_screen_text_too_small"); break
    if any(_hit(a, b) for a in texts for b in objects + images):
        codes.append("school_text_object_overlap")
    if any(_hit(a, b) for i, a in enumerate(images) for b in images[i + 1:]):
        codes.append("school_screen_overlap")
    if any(_hit(a, b) for i, a in enumerate(texts) for b in texts[i + 1:]):
        codes.append("school_text_overlap")
    strings = [r.get("text", "") for r in texts]
    joined = "\n".join(strings)
    if any(ex.forbidden_in(topic, s) for s in strings):
        codes.append("school_forbidden_text")
    percent = PCT.search(joined) or any(screens.get(r.get("src"), {}).get("percent") for r in images)
    if percent and ex.PRACTICE_LABEL not in strings:
        codes.append("school_percentage_without_practice_label")
    o = t["outro"]
    ms = frame * 1000 / 30
    sub = next((s for s in t["subtitles"] if s["start_ms"] <= ms < s["end_ms"]), None)
    if frame < o["gold_start_frame"]:
        title = [r.get("text") for r in texts if r.get("role") == "title"]
        if title[:2] != spec["title"]:
            codes.append("school_topic_title_missing")
    elif frame < o["black_start_frame"]:
        if ex.CTA not in strings or spec["comment_question"] not in strings:
            codes.append("school_gold_cta_missing")
        # Gold window: exactly the CTA and the topic question, once each, and no caption box.
        if (sorted(strings) != sorted([ex.CTA, spec["comment_question"]]) or len(set(strings)) != len(strings)
                or any(r.get("role") == "caption" for r in records)):
            codes.append("school_outro_duplicate_text")
        if images:
            codes.append("school_screen_in_outro")
    elif not set(ex.OUTRO_TEXTS) <= set(strings) or images:
        codes.append("school_outro_missing")
    if frame < o["gold_start_frame"] and sub and display(sub["text"]) not in [r.get("text") for r in texts if r.get("role") == "caption"]:
        codes.append("school_caption_missing")
    if any(r.get("role") == "caption" for r in texts) and frame >= o["black_start_frame"]:
        codes.append("school_caption_on_black")
    return codes


def verify_layout(path, video):
    if Path(path).is_symlink():
        raise ValueError("school_unsafe_layout")
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    lens = video["timeline"]["sceneFrames"]
    if len(rows) != sum(lens):
        raise ValueError("school_layout_frames_missing")
    offset, scene = 0, 0
    for frame, row in enumerate(rows):
        while frame >= offset + lens[scene]:
            offset += lens[scene]; scene += 1
        if row.get("frame") != frame or row.get("topic") != video["topic"] or row.get("scene") != scene:
            raise ValueError("school_layout_frame_mismatch")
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
        raise ValueError("school_full_audio_hold_required")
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
