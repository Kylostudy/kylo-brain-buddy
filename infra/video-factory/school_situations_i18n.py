"""Additive 26-language school-situation contract (school-situations-i18n-v1).

The four recipes are exactly the KyLogic-pinned contract (school-situations-i18n-contract.json);
HU v1/v2 validators, images, recipes and receipts stay immutable. One English törtes trial,
owner approval of that archived trial before any series; publication is never authorized here.
"""
import hashlib
import json
import re
import uuid
from pathlib import Path

from contract import canonical, keys, MAX_MANIFEST_BYTES

RENDERER = "school-situations-i18n-v1"
CONTRACT_ID = "kylo-school-situations-i18n-v1"
VERSION = "v1"
HERE = Path(__file__).parent
CONTRACT_PATH = HERE / "school-situations-i18n-contract.json"
CONTRACT_SHA256 = "dd17ee81195af471ba2f675d9c05831e3c37ac2eaaf28512c1083629fa4657e9"
APPROVED_PATH = HERE / "school-situations-i18n-approved.json"
if hashlib.sha256(CONTRACT_PATH.read_bytes()).hexdigest() != CONTRACT_SHA256:
    raise RuntimeError("sci_contract_checksum")
CONTRACT = json.loads(CONTRACT_PATH.read_text())
APPROVED = json.loads(APPROVED_PATH.read_text())
if APPROVED.get("contract_sha256") != CONTRACT_SHA256:
    raise RuntimeError("sci_approved_contract_mismatch")
TOPICS = ("tortes-egyenlet", "trigonometria", "analizis-zh", "hidrosztatikai-nyomas")
RECIPES = {r["videos"][0]["topic"]: r for r in CONTRACT["recipes"]}
LANGUAGES = tuple(RECIPES[TOPICS[0]]["languages"])
SCENES = ["school-situation-%s-i18n-v1" % t for t in TOPICS]
TRIAL = dict(CONTRACT["trial"])
MIN_TEXT_PX = CONTRACT["rules"]["min_screen_text_px"]
AUDIO_POLICY = CONTRACT["rules"]["audio_policy"]
SAFE = {"left": 65, "right": 950, "top": 231, "bottom": 1459}
TITLE_REGION = {"left": 65, "right": 950, "top": 231, "bottom": 395}
TASK_REGION = {"left": 85, "right": 930, "top": 400, "bottom": 1120}
CAPTION_REGION = {"left": 85, "right": 930, "top": 1170, "bottom": 1400}
PCT = re.compile(r"[0-9０-９٠-٩]\s*[%٪％]")


def recipe_id(topic):
    return "school-situation-%s-i18n" % topic


def targeted(raw):
    return isinstance(raw, dict) and (raw.get("renderer") == RENDERER or raw.get("recipe_id") in {recipe_id(t) for t in TOPICS})


def template(topic):
    return json.loads(json.dumps(RECIPES[topic]))


def keys_for(lang):
    return {"vo": "audio/%s/narration-mp3" % lang, "alignment": "timing/%s/alignment-json" % lang,
        "timeline": "timing/%s/timeline-json" % lang, "translations": "text/%s/translations-json" % lang}


def screens(topic, lang):
    return APPROVED["screens"][topic][lang]


def screen_errors(topic, lang):
    """Readable-text gate per pinned crop: measured source body text scaled to the fixed 845 px width.

    Task screen (01) is optional (omitted where it cannot reach the minimum); the mistake (03) and
    the hint/fix/result screens (04-06) are mandatory. Percentages are never visible.
    """
    errors, field = [], "%s.%s.screens" % (topic, lang)
    shots = APPROVED["screens"].get(topic, {}).get(lang)
    if not isinstance(shots, list):
        return [{"field": field, "code": "sci_screens_missing"}]
    groups = [s["group"] for s in shots]
    if groups != sorted(groups) or "03" not in groups or not {"04", "05", "06"} & set(groups) or not set(groups) <= {"01", "03", "04", "05", "06"} or groups.count("01") > 1:
        errors.append({"field": field, "code": "sci_screens_missing"})
    for s in shots:
        w, h = s["crop"][2] - s["crop"][0], s["crop"][3] - s["crop"][1]
        if (w, h) != (s["width"], s["height"]) or s["source_text_px"] * 845 / w < MIN_TEXT_PX or s["asset"] != "screens/%s/%s-%s.png" % (lang, topic, s["id"]):
            errors.append({"field": field + "." + s["id"], "code": "sci_screen_text_too_small"})
        if s.get("percent_visible") is not False:
            errors.append({"field": field + "." + s["id"], "code": "sci_screen_percentage_visible"})
    return errors


def timeline_errors(video, t, files):
    """Every rule for one staged timeline; boundaries derive from cumulative sceneFrames."""
    f, e = t.get("sceneFrames"), []
    field = video["video_id"]
    if not isinstance(f, list) or len(f) != 4 or any(type(n) is not int or n <= 0 for n in f):
        return [{"field": field + ".sceneFrames", "code": "sci_scene_frames_invalid"}]
    end, timing = 0, []
    for n in f:
        timing.append({"start_ms": round(end * 1000 / 30), "end_ms": round((end + n) * 1000 / 30)}); end += n
    if timing != t.get("timing") or round(end * 1000 / 30) != t.get("duration_ms") or t.get("duration_ms") != video["duration_ms"] or end != video["frames"]:
        e.append({"field": field + ".timing", "code": "sci_frame_timing_mismatch"})
    o = t.get("outro", {})
    audio_end = t.get("audio_duration_seconds", 0) * 30
    if o.get("gold_start_frame") != end - f[3] or o.get("end_frame") != end:
        e.append({"field": field + ".outro", "code": "sci_outro_frames_mismatch"})
    elif not (audio_end + 27 <= o.get("black_start_frame", 0) <= audio_end + 36) or end - o["black_start_frame"] != CONTRACT["rules"]["black_outro_frames"]:
        e.append({"field": field + ".outro", "code": "sci_outro_hold_invalid"})
    if t.get("audio_policy") != AUDIO_POLICY:
        e.append({"field": field + ".audio_policy", "code": "sci_audio_policy_invalid"})
    if t.get("protected_windows_ms") != [{"start_ms": 0, "end_ms": t.get("duration_ms")}]:
        e.append({"field": field + ".protected_windows_ms", "code": "sci_timeline_not_protected"})
    subs = t.get("subtitles")
    if not isinstance(subs, list) or not subs:
        e.append({"field": field + ".subtitles", "code": "sci_subtitles_missing"}); subs = []
    for s in subs:
        sc = s.get("scene")
        if type(sc) is not int or not 0 <= sc <= 3 or not isinstance(s.get("text"), str) or not s["text"].strip():
            e.append({"field": field + ".subtitles", "code": "sci_subtitle_invalid"}); break
        if not (timing[sc]["start_ms"] <= s["start_ms"] < s["end_ms"] <= timing[sc]["end_ms"]):
            e.append({"field": field + ".subtitles", "code": "sci_subtitle_outside_scene"}); break
        if s["end_ms"] > t.get("audio_duration_seconds", 0) * 1000 + 2:
            e.append({"field": field + ".subtitles", "code": "sci_subtitle_outside_audio"}); break
    texts = t.get("texts", {})
    if (not isinstance(texts, dict) or set(texts) != {"cta", "topic_question", "domain"} or texts.get("domain") != "kylo.study"
            or not all(isinstance(texts.get(k), str) and texts[k].strip() for k in ("cta", "topic_question"))):
        e.append({"field": field + ".texts", "code": "sci_outro_texts_invalid"})
    if (t.get("topic") != video["topic"] or t.get("language") != video["language"] or t.get("direction") != video["direction"]
            or t.get("fps") != 30 or (t.get("width"), t.get("height")) != (1080, 1920)
            or video["direction"] != ("rtl" if video["language"] in CONTRACT["rules"]["rtl_languages"] else "ltr")):
        e.append({"field": field + ".identity", "code": "sci_timeline_identity"})
    if (t.get("safe_zone"), t.get("task_region"), t.get("caption_region")) != (SAFE, TASK_REGION, CAPTION_REGION):
        e.append({"field": field + ".regions", "code": "sci_region_mismatch"})
    if t.get("screen") != video["screen"]:
        e.append({"field": field + ".screen", "code": "sci_screen_identity"})
    audio = files.get(keys_for(video["language"])["vo"], {})
    if (t.get("audio_sha256") != audio.get("sha256") or t.get("audio_bytes") != audio.get("bytes")
            or t.get("audio_duration_seconds") != video["audio_duration_seconds"] or t.get("owner_approval", {}).get("publish") is not False):
        e.append({"field": field + ".audio", "code": "sci_audio_identity"})
    return e


def title(translations, topic):
    lines = translations["topics"][topic]["scenes"][0]
    return [lines[0]["display"], lines[1]["display"]]


def _differences(value, expected, field, errors):
    if type(value) is not type(expected):
        errors.append({"field": field, "code": "sci_type_mismatch"}); return
    if isinstance(expected, dict):
        for key in sorted(set(value) | set(expected)):
            if key not in value or key not in expected:
                errors.append({"field": field + "." + key, "code": "sci_field_mismatch"})
            else:
                _differences(value[key], expected[key], field + "." + key, errors)
    elif isinstance(expected, list):
        if len(value) != len(expected):
            errors.append({"field": field, "code": "sci_list_length"})
        for i, (a, b) in enumerate(zip(value, expected)):
            _differences(a, b, "%s[%d]" % (field, i), errors)
    elif value != expected:
        errors.append({"field": field, "code": "sci_approved_value_mismatch"})


def diagnose(raw):
    """All field errors in one pass."""
    if not isinstance(raw, dict):
        return [{"field": "manifest", "code": "sci_object_required"}]
    topic = next((t for t in TOPICS if raw.get("recipe_id") == recipe_id(t)), None)
    if topic is None:
        return [{"field": "recipe_id", "code": "sci_unknown_recipe"}]
    errors = []
    _differences(raw, template(topic), "manifest", errors)
    for lang in LANGUAGES:
        errors += screen_errors(topic, lang)
    if len(canonical(raw)) > MAX_MANIFEST_BYTES:
        errors.append({"field": "manifest", "code": "sci_manifest_limit"})
    return errors


def validate(raw):
    errors = diagnose(raw)
    if errors:
        raise ValueError("sci_recipe_invalid: " + json.dumps(errors[:100]))
    return raw


def validate_request(raw, stage=None):
    if not isinstance(raw, dict) or set(raw) != {"manifest", "video"}:
        raise ValueError("sci_request_invalid")
    validate(raw["manifest"])
    video = raw["video"]
    if video not in raw["manifest"]["videos"]:
        raise ValueError("sci_request_video")
    if stage is not None:
        k = keys_for(video["language"])
        t = json.loads((Path(stage) / k["timeline"]).read_text())
        errors = timeline_errors(video, t, {f["key"]: f for f in raw["manifest"]["files"]})
        if errors:
            raise ValueError(errors[0]["code"])
        tr = json.loads((Path(stage) / k["translations"]).read_text())
        if len(title(tr, video["topic"])) != 2 or tr.get("cta") != t["texts"]["cta"]:
            raise ValueError("sci_translations_invalid")
    return raw


def validate_command(raw):
    from contract import validate_command as legacy
    keys(raw, {"schema_version", "delivery_id", "operation", "payload"}, {"schema_version", "delivery_id", "operation", "payload"})
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1 or str(uuid.UUID(raw["delivery_id"])) != raw["delivery_id"]:
        raise ValueError("sci_command_invalid")
    op, p = raw["operation"], raw["payload"]
    if op == "register_recipe":
        validate(p); return raw
    if op == "self_check":
        keys(p, {"contract_id"}, {"contract_id"})
        if p["contract_id"] != CONTRACT_ID:
            raise ValueError("sci_contract_invalid")
        return raw
    if op == "trial":
        allowed = {"recipe_id", "version", "video_id", "preflight_event_id"}
        keys(p, allowed, allowed)
        if p["version"] != VERSION or str(uuid.UUID(p["preflight_event_id"])) != p["preflight_event_id"]:
            raise ValueError("sci_preflight_required")
        if (p["recipe_id"], p["video_id"]) != (TRIAL["recipe_id"], TRIAL["video_id"]):
            raise ValueError("sci_single_en_trial_only")
        return raw
    if op == "start_series":
        allowed = {"recipe_id", "version", "preflight_event_id", "approval"}
        keys(p, allowed, allowed)
        if p["version"] != VERSION or str(uuid.UUID(p["preflight_event_id"])) != p["preflight_event_id"]:
            raise ValueError("sci_preflight_required")
        if p["recipe_id"] not in {recipe_id(t) for t in TOPICS}:
            raise ValueError("sci_series_recipe_required")
        legacy(dict(raw, payload={k: v for k, v in p.items() if k != "preflight_event_id"}))
        return raw
    return legacy(raw)


def contract_export():
    """The pinned KyLogic contract plus the operational fields this renderer adds."""
    return {"contract_id": CONTRACT_ID, "renderer": RENDERER, "schema_version": 1, "version": VERSION,
        "contract_sha256": CONTRACT_SHA256, "approved_inputs_sha256": hashlib.sha256(APPROVED_PATH.read_bytes()).hexdigest(),
        "validator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "topics": list(TOPICS), "languages": list(LANGUAGES), "total_videos": 104, "scenes": SCENES,
        "recipe_ids": [recipe_id(t) for t in TOPICS], "input_keys": keys_for("<language>"),
        "safe_zone": SAFE, "title_region": TITLE_REGION, "task_region": TASK_REGION, "caption_region": CAPTION_REGION,
        "min_screen_text_px": MIN_TEXT_PX, "percentages_on_screen": False, "audio_policy": AUDIO_POLICY,
        "tight_cut": False, "publish": False, "concurrency": 1, "batch_size": 5,
        "operations": {
            "register_recipe": {"schema_version": 1, "delivery_id": "UUID", "operation": "register_recipe", "payload": "one exact recipe from the pinned contract"},
            "self_check": {"schema_version": 1, "delivery_id": "UUID", "operation": "self_check", "payload": {"contract_id": CONTRACT_ID}},
            "trial": {"schema_version": 1, "delivery_id": "UUID", "operation": "trial", "payload": {"recipe_id": TRIAL["recipe_id"], "version": VERSION,
                "video_id": TRIAL["video_id"], "preflight_event_id": "UUID of the ACKed aggregate self_check event"}},
            "start_series": {"schema_version": 1, "delivery_id": "UUID", "operation": "start_series", "payload": {"recipe_id": recipe_id("tortes-egyenlet"), "version": VERSION,
                "preflight_event_id": "UUID of the ACKed aggregate self_check event",
                "approval": {"approval_id": "UUID", "recipe_sha256": "canonical exact recipe SHA256", "trial_receipt_sha256": "canonical archived tortes-egyenlet-en trial receipt SHA256",
                    "approved_at": "UTC epoch seconds", "owner_authorized": True}}}},
        "series_order": list(TOPICS), "trial_in_series": "tortes-egyenlet-en is reused from the verified archived trial, never rendered twice",
        "preflight_required": "four exact recipes, 104 videos x 4 inputs, decoded audio, staged timelines, crops, reviewed image, fonts/glyphs, disk; ACK before trial or series",
        "archive_overwrite": False, "narration_regenerate": False}
