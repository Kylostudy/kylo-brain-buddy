"""Readback for 26-language school situations: full decoded audio and every measured frame.

Shared decode/waveform helpers come from the unchanged HU v2 media module; layout rules are
language-aware (texts from the pinned timeline/translations) and percentages are never allowed.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import school_situations_i18n as ex
import array
import subprocess


def duration(path):
    """Native-rate sample count of the fully decoded first audio stream."""
    data = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], timeout=30))
    streams = [s for s in data["streams"] if s["codec_type"] == "audio"]
    if len(streams) != 1:
        raise ValueError("sci_audio_stream")
    rate, channels = int(streams[0]["sample_rate"]), int(streams[0]["channels"])
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0",
        "-c:a", "pcm_s16le", "-f", "s16le", "-"], check=True, capture_output=True, timeout=120).stdout
    if not raw or len(raw) % (2 * channels):
        raise ValueError("sci_audio_decode")
    samples = len(raw) // (2 * channels)
    return {"seconds": samples / rate, "samples": samples, "sample_rate": rate, "channels": channels}


def pcm(path):
    data = subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "48000", "-f", "s16le", "-"], timeout=240)
    out = array.array("h"); out.frombytes(data)
    return out


def waveform_metrics(reference, actual):
    if len(actual) < len(reference) or not reference:
        raise ValueError("sci_audio_truncated")
    dot = sum(a * b for a, b in zip(reference, actual))
    energy = sum(a * a for a in reference)
    actual_energy = sum(b * b for b in actual[:len(reference)])
    if not energy or not actual_energy:
        raise ValueError("sci_empty_waveform")
    similarity = dot / math.sqrt(energy * actual_energy)
    gain = math.sqrt(actual_energy / energy)
    error = math.sqrt(sum((a - b) ** 2 for a, b in zip(reference, actual)) / energy)
    if similarity < .99 or not .95 <= gain <= 1.05 or error > .15:
        raise ValueError("sci_audio_waveform_mismatch")
    return {"similarity": round(similarity, 6), "gain": round(gain, 6), "relative_error": round(error, 6),
        "reference_samples": len(reference), "actual_samples": len(actual), "sample_rate": 48000, "comparison_start_ms": 0}


def _inside(r, box):
    return box["left"] - .5 <= r["left"] < r["right"] <= box["right"] + .5 and box["top"] - .5 <= r["top"] < r["bottom"] <= box["bottom"] + .5


def _hit(a, b):
    return a["left"] < b["right"] - .5 and a["right"] > b["left"] + .5 and a["top"] < b["bottom"] - .5 and a["bottom"] > b["top"] + .5


def context(root, video):
    k = ex.keys_for(video["language"])
    t = json.loads((Path(root) / k["timeline"]).read_text())
    tr = json.loads((Path(root) / k["translations"]).read_text())
    return t, ex.title(tr, video["topic"])


def check_frame(row, frame, video, t, title):
    topic, lang = video["topic"], video["language"]
    screens = {"screens/%s-%s.png" % (topic, s["id"]): s for s in ex.screens(topic, lang)}
    regions = {"title": ex.TITLE_REGION, "task": ex.TASK_REGION, "caption": ex.CAPTION_REGION}
    codes = []
    records = row.get("records")
    if not isinstance(records, list) or not any(r.get("kind") == "text" for r in records):
        return ["sci_layout_empty"]
    for r in records:
        if any(type(r.get(k)) not in (int, float) or not math.isfinite(r[k]) for k in ("left", "right", "top", "bottom")):
            return ["sci_layout_bounds_missing"]
        if not _inside(r, ex.SAFE):
            codes.append("sci_unsafe_bounds")
        elif r.get("role") not in regions or not _inside(r, regions[r["role"]]):
            codes.append("sci_region_violation")
    texts = [r for r in records if r.get("kind") == "text"]
    objects = [r for r in records if r.get("kind") == "object"]
    images = [r for r in records if r.get("kind") == "image"]
    if any(r.get("src") not in screens or r.get("role") != "task" for r in images):
        codes.append("sci_unapproved_screen")
    for r in images:
        s = screens.get(r.get("src"))
        if s and s["source_text_px"] * (r["right"] - r["left"]) / s["width"] < ex.MIN_TEXT_PX - .01:
            codes.append("sci_screen_text_too_small"); break
    if any(_hit(a, b) for a in texts for b in objects + images):
        codes.append("sci_text_object_overlap")
    if any(_hit(a, b) for i, a in enumerate(images) for b in images[i + 1:]):
        codes.append("sci_screen_overlap")
    if any(_hit(a, b) for i, a in enumerate(texts) for b in texts[i + 1:]):
        codes.append("sci_text_overlap")
    strings = [r.get("text", "") for r in texts]
    if ex.PCT.search("\n".join(strings)) or any(screens.get(r.get("src"), {}).get("percent_visible") is not False for r in images):
        codes.append("sci_percentage_on_screen")
    o, tx = t["outro"], t["texts"]
    ms = frame * 1000 / 30
    sub = next((s for s in t["subtitles"] if s["scene"] < 3 and s["start_ms"] <= ms < s["end_ms"]), None)
    allowed = set(title) | {s["text"] for s in t["subtitles"] if s["scene"] < 3} | {"x = ?"}
    if frame < o["gold_start_frame"]:
        if [r.get("text") for r in texts if r.get("role") == "title"][:2] != title:
            codes.append("sci_topic_title_missing")
        if any(s not in allowed for s in strings):
            codes.append("sci_untranslated_text")
    elif frame < o["black_start_frame"]:
        if (sorted(strings) != sorted([tx["cta"], tx["topic_question"]]) or len(set(strings)) != len(strings)
                or any(r.get("role") == "caption" for r in records)):
            codes.append("sci_outro_duplicate_text")
        if images:
            codes.append("sci_screen_in_outro")
    elif strings != [tx["domain"]] or images:
        codes.append("sci_outro_missing")
    if frame < o["gold_start_frame"] and sub and sub["text"] not in [r.get("text") for r in texts if r.get("role") == "caption"]:
        codes.append("sci_caption_missing")
    if any(r.get("role") == "caption" for r in records) and frame >= o["gold_start_frame"]:
        codes.append("sci_caption_in_outro")
    return codes


def verify_layout(path, video, t, title):
    if Path(path).is_symlink():
        raise ValueError("sci_unsafe_layout")
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    lens = t["sceneFrames"]
    if len(rows) != sum(lens) or len(rows) != video["frames"]:
        raise ValueError("sci_layout_frames_missing")
    offset, scene, low = 0, 0, None
    for frame, row in enumerate(rows):
        while frame >= offset + lens[scene]:
            offset += lens[scene]; scene += 1
        if row.get("frame") != frame or row.get("topic") != video["topic"] or row.get("language") != video["language"] or row.get("scene") != scene:
            raise ValueError("sci_layout_frame_mismatch")
        codes = check_frame(row, frame, video, t, title)
        if codes:
            raise ValueError(codes[0])
    return {"frames": len(rows), "all_frames_checked": True, "safe_zone": ex.SAFE,
        "min_screen_text_px": min(s["source_text_px"] * 845 / s["width"] for s in ex.screens(video["topic"], video["language"])),
        "layout_sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest()}


def verify(output, root, layout, video):
    t, title = context(root, video)
    audio = Path(root) / ex.keys_for(video["language"])["vo"]
    reference, actual = pcm(audio), pcm(output)
    if abs(len(actual) / 48 - t["duration_ms"]) > 100 or len(actual) - len(reference) < 48000 * 2.9:
        raise ValueError("sci_full_audio_hold_required")
    return {"waveform": waveform_metrics(reference, actual), "layout": verify_layout(layout, video, t, title), "tight_cut": False,
        "language": video["language"], "original_audio_sha256": hashlib.sha256(audio.read_bytes()).hexdigest()}


if __name__ == "__main__":
    if sys.argv[1] == "duration":
        print(json.dumps(duration(sys.argv[2])))
    elif sys.argv[1] == "verify":
        video = json.loads(Path(sys.argv[5]).read_text())["video"]
        print(json.dumps(verify(sys.argv[2], sys.argv[6], sys.argv[4], video)))
    else:
        raise SystemExit(2)
