"""Independent exact-data contract for three owner-approved Hungarian exam-situation trials.

IELTS Writing Task 2, Goethe B2 Schreiben Teil 1 and TOEFL Take an Interview.
Approved WAV/alignment/timeline bytes are immutable checksum-pinned inputs; a
recipe carries no code, URL, speed control, narration request or series authority.
"""
import copy
import hashlib
import json
from pathlib import Path

RENDERER = "exam-situations-hu-v1"
CONTRACT_ID = "kylo-exam-situations-hu-v1"
APPROVED_PATH = Path(__file__).parent / "exam-situations-approved.json"
APPROVED = json.loads(APPROVED_PATH.read_text())
EXAMS = ("ielts", "goethe-b2", "toefl")
SCENES = ["exam-situation-%s-hu-v1" % e for e in EXAMS]
SAFE = {"left": 65, "right": 950, "top": 231, "bottom": 1459}
TITLE_REGION = {"left": 65, "right": 950, "top": 231, "bottom": 395}
CTA = "Próbáld ki ingyen 14 napig!"
OUTRO_TEXTS = ("kylo.study", "A te AI magántanárod")
PRACTICE_LABEL = "gyakorlási visszajelzés, nem hivatalos eredmény"
# Claims the owner-approved real-screen check ruled out per exam.
FORBIDDEN = {
    "ielts": ("Band", "band score", "hivatalos pontszám"),
    "goethe-b2": ("Javítókulcs", "javítókulcs", "3 hiba", "három hiba", "Lösungsschlüssel"),
    "toefl": ("Érthetőség", "Folyamatosság", "Kiejtés", "Tempó", "15 sec", "45 sec", "15 mp", "45 mp"),
}


def targeted(raw):
    return isinstance(raw, dict) and (raw.get("renderer") == RENDERER or
        str(raw.get("recipe_id", "")).startswith("exam-situation-"))


def recipe_id(exam):
    return "exam-situation-%s-hu-trial" % exam


def template(exam):
    spec = APPROVED["exams"][exam]
    t = spec["timeline"]
    return copy.deepcopy({"schema_version": 1, "recipe_id": recipe_id(exam), "version": "v1",
        "renderer": RENDERER, "series": "other", "languages": ["hu"], "files": spec["files"],
        "videos": [{"video_id": exam + "-hu", "language": "hu", "exam": exam,
            "scene": "exam-situation-%s-hu-v1" % exam, "width": 1080, "height": 1920,
            "duration_ms": t["duration_ms"], "timeline": t,
            "audio": {"vo": "audio/narration-wav", "alignment": "timing/alignment-json", "timeline": "timing/timeline-json"}}]})


def timeline_errors(exam, t):
    """Every boundary is derived from cumulative sceneFrames; nothing independently authored."""
    errors = []
    f = t.get("sceneFrames")
    if not isinstance(f, list) or len(f) != 7 or any(type(n) is not int or n <= 0 for n in f):
        return [{"field": exam + ".sceneFrames", "code": "exsit_scene_frames_invalid"}]
    end, timing = 0, []
    for n in f:
        timing.append({"start_ms": round(end * 1000 / 30), "end_ms": round((end + n) * 1000 / 30)}); end += n
    if timing != t.get("timing") or round(end * 1000 / 30) != t.get("duration_ms"):
        errors.append({"field": exam + ".timing", "code": "exsit_frame_timing_mismatch"})
    o = t.get("outro", {})
    audio_end_frame = t.get("audio_duration_seconds", 0) * 30
    if o.get("gold_start_frame") != end - f[6] or o.get("end_frame") != end:
        errors.append({"field": exam + ".outro", "code": "exsit_outro_frames_mismatch"})
    elif not (audio_end_frame + 27 <= o.get("black_start_frame", 0) <= audio_end_frame + 36) or end - o["black_start_frame"] != 60:
        errors.append({"field": exam + ".outro", "code": "exsit_outro_hold_invalid"})
    if t.get("audio_policy") != {"playback_rate": 1, "start_ms": 0, "trim": False, "regenerate": False, "speed_filters": []}:
        errors.append({"field": exam + ".audio_policy", "code": "exsit_audio_policy_invalid"})
    if t.get("protected_windows_ms") != [{"start_ms": 0, "end_ms": t.get("duration_ms")}]:
        errors.append({"field": exam + ".protected_windows_ms", "code": "exsit_timeline_not_protected"})
    subs = t.get("subtitles", [])
    if not subs or subs[-1].get("text") != CTA or subs[-1]["start_ms"] < timing[6]["start_ms"]:
        errors.append({"field": exam + ".subtitles", "code": "exsit_cta_outside_gold_outro"})
    for s in subs:
        if not 0 <= s["start_ms"] < s["end_ms"] <= t.get("audio_duration_seconds", 0) * 1000 + 2:
            errors.append({"field": exam + ".subtitles", "code": "exsit_subtitle_outside_audio"}); break
        if any(word in s["text"] for word in FORBIDDEN[exam]):
            errors.append({"field": exam + ".subtitles", "code": "exsit_unverified_claim"}); break
    if t.get("exam") != exam or t.get("language") != "hu" or t.get("fps") != 30 or (t.get("width"), t.get("height")) != (1080, 1920):
        errors.append({"field": exam + ".identity", "code": "exsit_timeline_identity"})
    if t.get("safe_zone") != SAFE:
        errors.append({"field": exam + ".safe_zone", "code": "exsit_safe_zone_mismatch"})
    owner = t.get("owner_approval", {})
    audio = next(x for x in APPROVED["exams"][exam]["files"] if x["key"] == "audio/narration-wav")
    if owner.get("approved_audio_sha256") != audio["sha256"] or t.get("audio_sha256") != audio["sha256"] or owner.get("publish") is not False:
        errors.append({"field": exam + ".owner_approval", "code": "exsit_audio_not_owner_approved"})
    return errors


def _differences(value, expected, field, errors):
    if type(value) is not type(expected):
        errors.append({"field": field, "code": "exsit_type_mismatch"}); return
    if isinstance(expected, dict):
        for key in sorted(set(value) | set(expected)):
            if key not in value or key not in expected:
                errors.append({"field": field + "." + key, "code": "exsit_field_mismatch"})
            else:
                _differences(value[key], expected[key], field + "." + key, errors)
    elif isinstance(expected, list):
        if len(value) != len(expected):
            errors.append({"field": field, "code": "exsit_list_length"})
        for i, (a, b) in enumerate(zip(value, expected)):
            _differences(a, b, "%s[%d]" % (field, i), errors)
    elif value != expected:
        errors.append({"field": field, "code": "exsit_approved_value_mismatch"})


def diagnose(raw):
    """All field errors in one pass, never only the first one."""
    if not isinstance(raw, dict):
        return [{"field": "manifest", "code": "exsit_object_required"}]
    exams = [e for e in EXAMS if raw.get("recipe_id") == recipe_id(e)]
    if len(exams) != 1:
        return [{"field": "recipe_id", "code": "exsit_unknown_exam"}]
    errors = timeline_errors(exams[0], APPROVED["exams"][exams[0]]["timeline"])
    _differences(raw, template(exams[0]), "manifest", errors)
    return errors


def validate(raw):
    errors = diagnose(raw)
    if errors:
        raise ValueError("exsit_recipe_invalid: " + json.dumps(errors[:100]))
    return raw


def validate_request(raw, stage=None):
    if not isinstance(raw, dict) or set(raw) != {"manifest", "video"}:
        raise ValueError("exsit_request_invalid")
    validate(raw["manifest"])
    if raw["video"] != raw["manifest"]["videos"][0]:
        raise ValueError("exsit_request_video_mismatch")
    if stage is not None:
        staged = json.loads((Path(stage) / raw["video"]["audio"]["timeline"]).read_text())
        if staged != raw["video"]["timeline"]:
            raise ValueError("exsit_timeline_file_mismatch")
    return raw


def contract_export():
    return {"contract_id": CONTRACT_ID, "renderer": RENDERER, "scenes": SCENES, "exams": list(EXAMS),
        "approved_inputs_sha256": hashlib.sha256(APPROVED_PATH.read_bytes()).hexdigest(),
        "contract_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "recipes": [template(e) for e in EXAMS], "languages": ["hu"], "versions": ["v1"],
        "operations": ["register_recipe", "trial", "status", "preview", "pause", "resume", "retry"],
        "start_series": False, "concurrency": 1, "trial_order": list(EXAMS), "scene_frames_only": True,
        "accepted_audio": ["wav", "mp3"], "audio_policy": {"start_ms": 0, "playback_rate": 1, "trim": False,
            "regenerate": False, "speed_filters": [], "tight_cut": False, "shortest": False},
        "adapter": {"request": "/request.json", "inputs": "/recipe", "output": "/work/output.mp4"},
        "safe_zone": SAFE, "title_region": TITLE_REGION,
        "task_region": APPROVED["exams"]["ielts"]["timeline"]["task_region"],
        "caption_region": APPROVED["exams"]["ielts"]["timeline"]["caption_region"],
        "practice_label": PRACTICE_LABEL, "gold_cta": CTA, "outro_texts": list(OUTRO_TEXTS), "black_outro_ms": 2000}
