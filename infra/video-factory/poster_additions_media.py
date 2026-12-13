"""Additive poster readback; exact text multiplicities, four pinned exam kinds."""
import array
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import poster_topics as ex


def duration(path):
    data = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], timeout=30))
    streams = [s for s in data["streams"] if s["codec_type"] == "audio"]
    if len(streams) != 1:
        raise ValueError("pt_audio_stream")
    rate, channels = int(streams[0]["sample_rate"]), int(streams[0]["channels"])
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0",
        "-c:a", "pcm_s16le", "-f", "s16le", "-"], check=True, capture_output=True, timeout=120).stdout
    if not raw or len(raw) % (2 * channels):
        raise ValueError("pt_audio_decode")
    samples = len(raw) // (2 * channels)
    return {"seconds":samples / rate, "samples":samples, "sample_rate":rate, "channels":channels}


def audio_graph(inputs, lengths, output, extra_pad=False):
    command = ["ffmpeg", "-nostdin", "-v", "error", "-xerror"]
    for p in inputs:
        command += ["-i", str(p)]
    filters = []
    labels = []
    for i, frames in enumerate(lengths):
        label = f"a{i}"
        filters.append(f"[{i}:a:0]apad=whole_dur={frames / 30:.12f}[{label}]")
        labels.append(f"[{label}]")
    filters.append("".join(labels) + f"concat=n={len(labels)}:v=0:a=1" + (",apad" if extra_pad else "") + "[out]")
    command += ["-filter_complex", ";".join(filters), "-map", "[out]", "-ac", "1", "-ar", "48000", "-f", "s16le", str(output)]
    subprocess.run(command, check=True, capture_output=True, timeout=300)


def pcm(path):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "48000", "-f", "s16le", "-"], timeout=300)
    out = array.array("h"); out.frombytes(raw)
    return out


def waveform_metrics(reference, actual):
    if len(actual) < len(reference) or not reference:
        raise ValueError("pt_audio_truncated")
    dot = sum(a * b for a, b in zip(reference, actual))
    energy = sum(a * a for a in reference)
    actual_energy = sum(b * b for b in actual[:len(reference)])
    if not energy or not actual_energy:
        raise ValueError("pt_empty_waveform")
    similarity = dot / math.sqrt(energy * actual_energy)
    gain = math.sqrt(actual_energy / energy)
    error = math.sqrt(sum((a - b) ** 2 for a, b in zip(reference, actual)) / energy)
    if similarity < .99 or not .95 <= gain <= 1.05 or error > .15:
        raise ValueError("pt_audio_waveform_mismatch")
    return {"similarity":round(similarity, 6), "gain":round(gain, 6), "relative_error":round(error, 6),
        "reference_samples":len(reference), "actual_samples":len(actual), "sample_rate":48000, "comparison_start_ms":0}


def _inside(rect, box):
    return box["left"] - .5 <= rect["left"] < rect["right"] <= box["right"] + .5 and box["top"] - .5 <= rect["top"] < rect["bottom"] <= box["bottom"] + .5


def _hit(a, b):
    return a["left"] < b["right"] - .5 and a["right"] > b["left"] + .5 and a["top"] < b["bottom"] - .5 and a["bottom"] > b["top"] + .5


def check_frame(row, frame, video):
    codes = []
    records = row.get("records")
    if not isinstance(records, list) or not any(r.get("kind") == "text" for r in records):
        return ["pt_layout_empty"]
    regions = {"title":ex.TITLE_REGION, "body":ex.BODY_REGION, "overlay":ex.OVERLAY_REGION}
    for r in records:
        if any(type(r.get(k)) not in (int, float) or not math.isfinite(r[k]) for k in ("left", "right", "top", "bottom")):
            return ["pt_layout_bounds_missing"]
        if not _inside(r, ex.SAFE):
            codes.append("pt_unsafe_bounds")
        if r.get("kind") == "text" and (r.get("role") not in regions or not _inside(r, regions[r["role"]])):
            codes.append("pt_region_violation")
    texts = [r for r in records if r.get("kind") == "text"]
    images = [r for r in records if r.get("kind") == "image"]
    if any(_hit(a, b) for i, a in enumerate(texts) for b in texts[i + 1:]) or any(_hit(a, b) for a in texts for b in images):
        codes.append("pt_text_overlap")
    scene = next((s for s in video["scenes"] if s["start_frame"] <= frame < s["start_frame"] + s["frames"]), None)
    if scene is None:
        return ["pt_layout_frame_mismatch"]
    strings = [r.get("text", "") for r in texts]
    if ex.PCT.search("\n".join(strings)):
        codes.append("pt_invented_percentage")
    if scene["visual"] == "black-brand-outro":
        if strings != ["kylo.study", video["brand_slogan"]] or not images:
            codes.append("pt_black_outro_content")
    elif scene["visual"] == "gold-dog-cta":
        if strings != [scene["display"]] or not images or any(r.get("role") == "overlay" for r in texts):
            codes.append("pt_gold_outro_content")
    else:
        t = video["poster_texts"]
        expected = [t["headline"], t["highlight"], scene["display"], t["footer"], *(scene["overlay"] or [])]
        if sorted(strings) != sorted(expected) or images:
            codes.append("pt_poster_text_mismatch")
        if video.get("exam") and frame < 90 and not any(video["exam"] in text for text in strings):
            codes.append("pt_opening_name_missing")
        if bool(scene["overlay"]) != any(r.get("role") == "overlay" for r in texts):
            codes.append("pt_feedback_overlay")
    for r in texts:
        if type(r.get("font_px")) not in (int, float) or r["font_px"] < 26 or r.get("font_loaded") is not True:
            codes.append("pt_font_evidence")
    if scene["visual"] == "black-brand-outro":
        boxes = {"domain": [150,850,780,130], "slogan": [150,1010,780,110]}
        for r in texts:
            if r.get("box") != boxes.get(r.get("brand_role")):
                codes.append("pt_brand_center")
            if r.get("brand_role") == "slogan" and r.get("lines") != 1:
                codes.append("pt_slogan_not_one_line")
    return codes


def verify_layout(path, video):
    if Path(path).is_symlink():
        raise ValueError("pt_unsafe_layout")
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    if len(rows) != video["frames"]:
        raise ValueError("pt_layout_frames_missing")
    for frame, row in enumerate(rows):
        scene = next(i for i, s in enumerate(video["scenes"]) if s["start_frame"] <= frame < s["start_frame"] + s["frames"])
        if row.get("frame") != frame or row.get("video_id") != video["video_id"] or row.get("language") != video["language"] or row.get("scene") != scene:
            raise ValueError("pt_layout_frame_mismatch")
        codes = check_frame(row, frame, video)
        if codes:
            raise ValueError(codes[0])
    return {"frames":len(rows), "all_frames_checked":True, "safe_zone":ex.SAFE, "layout_sha256":hashlib.sha256(Path(path).read_bytes()).hexdigest()}


def verify(output, root, layout, video, reference_pcm=None):
    inputs = [Path(root) / s["audio"] for s in video["scenes"]]
    lengths = [s["frames"] for s in video["scenes"]]
    if reference_pcm is None:
        import tempfile
        with tempfile.TemporaryDirectory(prefix="poster-reference-", dir=Path(output).parent) as temporary:
            reference_path = Path(temporary) / "reference.s16le"
            audio_graph(inputs, lengths, reference_path)
            reference = array.array("h"); reference.frombytes(reference_path.read_bytes())
        if len(reference) != video["frames"] * 1600:
            raise ValueError("pt_addition_reference_length")
    else:
        reference = reference_pcm
    actual = pcm(output)
    if abs(len(actual) / 48 - video["duration_ms"]) > 100:
        raise ValueError("pt_output_duration")
    return {"waveform":waveform_metrics(reference, actual), "layout":verify_layout(layout, video), "tight_cut":False,
        "language":video["language"], "original_audio_sha256":{s["line"]:hashlib.sha256((Path(root) / s["audio"]).read_bytes()).hexdigest() for s in video["scenes"]},
        "unchanged_clips":True, "speech_speed":1.0}


if __name__ == "__main__":
    if sys.argv[1] == "duration":
        print(json.dumps(duration(sys.argv[2])))
    elif sys.argv[1] == "verify":
        video = json.loads(Path(sys.argv[3]).read_text())["video"]
        print(json.dumps(verify(sys.argv[2], sys.argv[5], sys.argv[4], video)))
    else:
        raise SystemExit(2)
