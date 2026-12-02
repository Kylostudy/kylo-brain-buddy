"""Additive v2 contract for the Hungarian school-situation trials (readable phone crops, clean gold outro).

v1 (school_situations.py), its image, recipes and archived receipts stay immutable.
Trigonometria gets its v2 recipe only from the separate pinned owner-approved addendum.

Törtes egyenlet, trigonometria, analízis ZH and hidrosztatikai nyomás.
Approved MP3/WAV/alignment/timeline bytes and the cropped real-screen assets are
immutable checksum-pinned data; a recipe carries no code, URL, speed control,
narration request or series authority.
"""
import copy
import hashlib
import json
import re
from pathlib import Path

RENDERER = "school-situations-hu-v2"
CONTRACT_ID = "kylo-school-situations-hu-v2"
APPROVED_PATH = Path(__file__).parent / "school-situations-v2-approved.json"
APPROVED = json.loads(APPROVED_PATH.read_text())
# Separate checksum-pinned trig addendum (owner-approved re-recorded audio, 2026-12-01); the
# v2 approved JSON above stays byte-identical. Without the exact addendum trig stays pending.
TRIG_ADDENDUM_PATH = Path(__file__).parent / "school-situations-v2-trig-approved.json"
TRIG_ADDENDUM_SHA256 = "13b0aafef966f5518b17b55737d41d70aa953189b68e06408c24142f8910538c"
TRIG_ADDENDUM = None
if TRIG_ADDENDUM_PATH.is_file():
    if hashlib.sha256(TRIG_ADDENDUM_PATH.read_bytes()).hexdigest() == TRIG_ADDENDUM_SHA256:
        TRIG_ADDENDUM = json.loads(TRIG_ADDENDUM_PATH.read_text())
        _trig = APPROVED["topics"]["trigonometria"]
        if (TRIG_ADDENDUM.get("base_approved_inputs_sha256") == hashlib.sha256(APPROVED_PATH.read_bytes()).hexdigest()
                and TRIG_ADDENDUM.get("topic") == "trigonometria"):
            _trig.pop("pending", None)
            _trig["files"] = TRIG_ADDENDUM["files"]
            _trig["timeline"] = TRIG_ADDENDUM["timeline"]
        else:
            _trig["pending"] = {"code": "school_v2_trig_addendum_mismatch"}
    else:
        APPROVED["topics"]["trigonometria"]["pending"] = {"code": "school_v2_trig_addendum_mismatch"}
TOPICS = ("tortes-egyenlet", "trigonometria", "analizis-zh", "hidrosztatikai-nyomas")
FIRST_TRIAL = "tortes-egyenlet"
SCENES = ["school-situation-%s-hu-v2" % t for t in TOPICS]
# Topics whose v2 recipe may be registered/trialled now; trig waits for owner audio review.
READY = tuple(t for t in TOPICS if "pending" not in APPROVED["topics"][t])
MIN_TEXT_PX = APPROVED["min_screen_text_px"]
VERSION = "v2"
SAFE = {"left": 65, "right": 950, "top": 231, "bottom": 1459}
TITLE_REGION = {"left": 65, "right": 950, "top": 231, "bottom": 395}
CTA = "Próbáld ki ingyen 14 napig!"
OUTRO_TEXTS = ("kylo.study", "A te AI magántanárod")
PRACTICE_LABEL = "gyakorlási visszajelzés, nem hivatalos eredmény"
# Pronunciation spellings and raw formula code must never be shown.
SHOWN_FORBIDDEN = ("zéhá", "Zéhá", "Kájló", "Lopitál", "iksz", "$", "\\frac", "\\sin", "\\text")
FORBIDDEN = {
    "tortes-egyenlet": (),
    "trigonometria": (),
    "analizis-zh": ("0/0",),
    "hidrosztatikai-nyomas": ("mélység", "Mélység"),
}
WORD_FORBIDDEN = {"hidrosztatikai-nyomas": re.compile(r"\bbar\b", re.I)}


def targeted(raw):
    """v2 only: the v2 renderer, or a school recipe explicitly at version v2."""
    return isinstance(raw, dict) and (raw.get("renderer") == RENDERER or
        (str(raw.get("recipe_id", "")).startswith("school-situation-") and raw.get("version") == VERSION))


def recipe_id(topic):
    return "school-situation-%s-hu-trial" % topic


def audio_key(topic):
    return APPROVED["topics"][topic]["files"][0]["key"]


def template(topic):
    spec = APPROVED["topics"][topic]
    t = spec["timeline"]
    return copy.deepcopy({"schema_version": 1, "recipe_id": recipe_id(topic), "version": VERSION,
        "renderer": RENDERER, "series": "other", "languages": ["hu"], "files": spec["files"],
        "videos": [{"video_id": topic + "-hu", "language": "hu", "topic": topic,
            "scene": "school-situation-%s-hu-v2" % topic, "width": 1080, "height": 1920,
            "duration_ms": t["duration_ms"], "timeline": t,
            "audio": {"vo": audio_key(topic), "alignment": "timing/alignment-json", "timeline": "timing/timeline-json"}}]})


def forbidden_in(topic, text):
    return (any(w in text for w in SHOWN_FORBIDDEN + FORBIDDEN[topic]) or
        bool(WORD_FORBIDDEN.get(topic) and WORD_FORBIDDEN[topic].search(text)))


def timeline_errors(topic, t):
    """Every boundary is derived from cumulative sceneFrames; nothing independently authored."""
    errors = []
    f = t.get("sceneFrames")
    if not isinstance(f, list) or len(f) != 4 or any(type(n) is not int or n <= 0 for n in f):
        return [{"field": topic + ".sceneFrames", "code": "school_scene_frames_invalid"}]
    end, timing = 0, []
    for n in f:
        timing.append({"start_ms": round(end * 1000 / 30), "end_ms": round((end + n) * 1000 / 30)}); end += n
    if timing != t.get("timing") or round(end * 1000 / 30) != t.get("duration_ms"):
        errors.append({"field": topic + ".timing", "code": "school_frame_timing_mismatch"})
    o = t.get("outro", {})
    audio_end_frame = t.get("audio_duration_seconds", 0) * 30
    if o.get("gold_start_frame") != end - f[3] or o.get("end_frame") != end:
        errors.append({"field": topic + ".outro", "code": "school_outro_frames_mismatch"})
    elif not (audio_end_frame + 27 <= o.get("black_start_frame", 0) <= audio_end_frame + 36) or end - o["black_start_frame"] != 60:
        errors.append({"field": topic + ".outro", "code": "school_outro_hold_invalid"})
    if t.get("audio_policy") != {"playback_rate": 1, "start_ms": 0, "trim": False, "regenerate": False, "speed_filters": []}:
        errors.append({"field": topic + ".audio_policy", "code": "school_audio_policy_invalid"})
    if t.get("protected_windows_ms") != [{"start_ms": 0, "end_ms": t.get("duration_ms")}]:
        errors.append({"field": topic + ".protected_windows_ms", "code": "school_timeline_not_protected"})
    subs = t.get("subtitles", [])
    if not subs or not subs[-1].get("text", "").endswith("Írd meg kommentben!") or subs[-1]["start_ms"] < timing[3]["start_ms"]:
        errors.append({"field": topic + ".subtitles", "code": "school_comment_question_outside_gold_outro"})
    for s in subs:
        if not 0 <= s["start_ms"] < s["end_ms"] <= t.get("audio_duration_seconds", 0) * 1000 + 2:
            errors.append({"field": topic + ".subtitles", "code": "school_subtitle_outside_audio"}); break
        if forbidden_in(topic, s["text"]):
            errors.append({"field": topic + ".subtitles", "code": "school_forbidden_text"}); break
    if t.get("topic") != topic or t.get("language") != "hu" or t.get("fps") != 30 or (t.get("width"), t.get("height")) != (1080, 1920):
        errors.append({"field": topic + ".identity", "code": "school_timeline_identity"})
    if t.get("safe_zone") != SAFE:
        errors.append({"field": topic + ".safe_zone", "code": "school_safe_zone_mismatch"})
    owner = t.get("owner_approval", {})
    audio = APPROVED["topics"][topic]["files"][0]
    if (owner.get("approved_audio_sha256") != audio["sha256"] or t.get("audio_sha256") != audio["sha256"]
            or t.get("audio_bytes") != audio["bytes"] or owner.get("publish") is not False):
        errors.append({"field": topic + ".owner_approval", "code": "school_audio_not_owner_approved"})
    return errors


def screen_errors(topic):
    """Readable-text gate per crop: displayed glyph height from the fixed 845 px width scale."""
    errors = []
    for s in APPROVED["topics"][topic]["screens"]:
        w = s["crop"][2] - s["crop"][0]
        if (w, s["crop"][3] - s["crop"][1]) != (s["width"], s["height"]) or s["source_text_px"] * s["display_width"] / w < MIN_TEXT_PX:
            errors.append({"field": "%s.screens.%s" % (topic, s["id"]), "code": "school_screen_text_too_small"})
    return errors


def _differences(value, expected, field, errors):
    if type(value) is not type(expected):
        errors.append({"field": field, "code": "school_type_mismatch"}); return
    if isinstance(expected, dict):
        for key in sorted(set(value) | set(expected)):
            if key not in value or key not in expected:
                errors.append({"field": field + "." + key, "code": "school_field_mismatch"})
            else:
                _differences(value[key], expected[key], field + "." + key, errors)
    elif isinstance(expected, list):
        if len(value) != len(expected):
            errors.append({"field": field, "code": "school_list_length"})
        for i, (a, b) in enumerate(zip(value, expected)):
            _differences(a, b, "%s[%d]" % (field, i), errors)
    elif value != expected:
        errors.append({"field": field, "code": "school_approved_value_mismatch"})


def diagnose(raw):
    """All field errors in one pass, never only the first one."""
    if not isinstance(raw, dict):
        return [{"field": "manifest", "code": "school_object_required"}]
    topics = [t for t in TOPICS if raw.get("recipe_id") == recipe_id(t)]
    if len(topics) != 1:
        return [{"field": "recipe_id", "code": "school_unknown_topic"}]
    if topics[0] not in READY:
        return [{"field": topics[0], "code": APPROVED["topics"][topics[0]]["pending"]["code"]}]
    errors = timeline_errors(topics[0], APPROVED["topics"][topics[0]]["timeline"]) + screen_errors(topics[0])
    _differences(raw, template(topics[0]), "manifest", errors)
    return errors


def validate(raw):
    errors = diagnose(raw)
    if errors:
        raise ValueError("school_recipe_invalid: " + json.dumps(errors[:100]))
    return raw


def validate_request(raw, stage=None):
    if not isinstance(raw, dict) or set(raw) != {"manifest", "video"}:
        raise ValueError("school_request_invalid")
    validate(raw["manifest"])
    if raw["video"] != raw["manifest"]["videos"][0]:
        raise ValueError("school_request_video_mismatch")
    if stage is not None:
        staged = json.loads((Path(stage) / raw["video"]["audio"]["timeline"]).read_text())
        if staged != raw["video"]["timeline"]:
            raise ValueError("school_timeline_file_mismatch")
    return raw


def contract_export():
    t0 = APPROVED["topics"][FIRST_TRIAL]["timeline"]
    pending = {t: APPROVED["topics"][t]["pending"] for t in TOPICS if t not in READY}
    return {"contract_id": CONTRACT_ID, "schema_version": 1, "renderer": RENDERER, "scenes": SCENES, "topics": list(TOPICS),
        "approved_inputs_sha256": hashlib.sha256(APPROVED_PATH.read_bytes()).hexdigest(),
        "trig_addendum_sha256": TRIG_ADDENDUM_SHA256 if TRIG_ADDENDUM else None,
        "contract_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "recipes": [template(t) for t in READY], "pending_topics": pending, "languages": ["hu"], "versions": [VERSION],
        "operations": ["register_recipe", "trial", "status", "preview", "pause", "resume", "retry"],
        "start_series": False, "concurrency": 1, "first_trial": FIRST_TRIAL,
        "later_trials_require": "completed first trial + owner review", "scene_frames_only": True, "scene_count": 4,
        "accepted_audio": {t: audio_key(t) for t in READY}, "audio_policy": {"start_ms": 0, "playback_rate": 1, "trim": False,
            "regenerate": False, "speed_filters": [], "tight_cut": False, "shortest": False},
        "adapter": {"request": "/request.json", "inputs": "/recipe", "output": "/work/output.mp4"},
        "safe_zone": SAFE, "title_region": TITLE_REGION, "task_region": t0["task_region"], "caption_region": t0["caption_region"],
        "practice_label": PRACTICE_LABEL, "gold_cta": CTA, "outro_texts": list(OUTRO_TEXTS), "black_outro_ms": 2000,
        "min_screen_text_px": MIN_TEXT_PX, "gold_outro_texts": "CTA + topic comment question only; no caption box",
        "screenshot_package_sha256": APPROVED["screenshot_package_sha256"],
        "screens": {t: [{k: s[k] for k in ("id", "source", "source_sha256", "crop", "sha256", "percent", "min_text_px")} for s in APPROVED["topics"][t]["screens"]] for t in TOPICS}}
