"""Additive exact 260-video poster-topics campaign (26 languages, Chinese held back); v1-v4 poster recipes, receipts and archives stay unchanged."""
import hashlib
import json
import re
import uuid
from pathlib import Path

from contract import canonical, digest, keys, MAX_MANIFEST_BYTES, MAX_PACKAGE_BYTES

RENDERER = "poster-topics-v1"
CONTRACT_ID = "kylo-poster-topics-20261214-v1"
VERSION = "v1"
HERE = Path(__file__).parent
CONTRACT_PATH = HERE / "poster-topics-v1-contract.json"
CONTRACT_SHA256 = "1a43b0a4a91a1b3077fdf751f025f38d12dcbb82568f1fd7e1d42dc630889304"
if hashlib.sha256(CONTRACT_PATH.read_bytes()).hexdigest() != CONTRACT_SHA256:
    raise RuntimeError("pt_contract_checksum")
CONTRACT = json.loads(CONTRACT_PATH.read_text())
RECIPES = {r["recipe_id"]:r for r in CONTRACT["recipes"]}
ORDER = [r["recipe_id"] for r in sorted(CONTRACT["recipes"], key=lambda r: r["topic_index"])]
LANGUAGES = tuple(CONTRACT["languages"])
SCENES = [f"poster-topic-{i:02d}-v1" for i in range(1, len(ORDER) + 1)]
TRIAL = dict(CONTRACT["trial"])
IDENTITIES = CONTRACT["identities"]
RULES = CONTRACT["rules"]
AUDIO_POLICY = RULES["audio_policy"]
SLOGAN_FIELD = re.compile(r"manifest\.videos\[\d+\]\.brand_slogan")
SAFE = {"left":65, "right":950, "top":231, "bottom":1459}
TITLE_REGION = {"left":65, "right":950, "top":231, "bottom":395}
BODY_REGION = {"left":85, "right":930, "top":250, "bottom":1370}
OVERLAY_REGION = {"left":85, "right":930, "top":1000, "bottom":1370}
PCT = re.compile(r"[0-9０-９٠-٩]\s*[%٪％]")


def targeted(raw):
    return isinstance(raw, dict) and (raw.get("renderer") == RENDERER or raw.get("recipe_id") in RECIPES)


def template(recipe_id):
    if recipe_id not in RECIPES:
        raise ValueError("pt_unknown_recipe")
    return json.loads(json.dumps(RECIPES[recipe_id]))


def _differences(value, expected, field, errors):
    if type(value) is not type(expected) and not (type(value) in (int, float) and type(expected) in (int, float)):
        errors.append({"field":field, "code":"pt_type_mismatch"}); return
    if isinstance(expected, dict):
        for key in sorted(set(value) | set(expected)):
            if key not in value or key not in expected:
                errors.append({"field":field + "." + key, "code":"pt_field_mismatch"})
            else:
                _differences(value[key], expected[key], field + "." + key, errors)
    elif isinstance(expected, list):
        if len(value) != len(expected):
            errors.append({"field":field, "code":"pt_list_length"})
        for i, (a, b) in enumerate(zip(value, expected)):
            _differences(a, b, f"{field}[{i}]", errors)
    elif value != expected:
        error = {"field":field, "code":"pt_approved_value_mismatch"}
        if SLOGAN_FIELD.fullmatch(field) and isinstance(value, str) and len(value) <= 80:
            error.update(expected=expected, received=value)
        errors.append(error)


def video_errors(video):
    errors = []
    def err(code):
        errors.append({"field":video.get("video_id", "video"), "code":code})
    scenes = video.get("scenes", [])
    if len(scenes) not in RULES["scene_counts"] or video.get("frames") != sum(s.get("frames", 0) for s in scenes):
        err("pt_scene_frames")
    if video.get("duration_ms") != round(video.get("frames", 0) * 1000 / 30):
        err("pt_duration")
    if video.get("language") not in LANGUAGES:
        err("pt_language_not_allowed")
    posters = [s for s in scenes if s.get("visual") == "exam-poster"]
    if not posters or [s.get("visual") for s in scenes] != ["exam-poster"] * len(posters) + ["gold-dog-cta", "black-brand-outro"]:
        err("pt_scene_order")
    elif video.get("kind") == "ielts":
        e = video.get("opening_exam_name_end_seconds")
        if type(e) not in (int, float) or e > RULES["opening_exam_name_deadline_seconds"]:
            err("pt_opening_name_after_3s")
        last = posters[-1]
        if last.get("overlay") != RULES["feedback_overlays"].get(video.get("language")) or last.get("frames", 0) < RULES["feedback_min_frames"] \
                or any(s.get("overlay") for s in scenes if s is not last):
            err("pt_feedback_overlay")
    elif any(s.get("overlay") for s in scenes):
        err("pt_overlay_not_allowed")
    if scenes and (scenes[-1].get("line") != "brand-01" or scenes[-1].get("frames", 0) < RULES["black_outro_min_frames"]):
        err("pt_black_outro")
    texts = list((video.get("poster_texts") or {}).values())
    for s in scenes:
        if s.get("audio_duration_seconds", 0) > s.get("frames", 0) / 30 + .002:
            err("pt_audio_exceeds_scene")
        texts += [s.get("display", "")] + list(s.get("overlay") or [])
    if PCT.search(" ".join(texts)):
        err("pt_invented_percentage")
    return errors


def diagnose(raw):
    if not isinstance(raw, dict):
        return [{"field":"manifest", "code":"pt_object_required"}]
    if raw.get("recipe_id") not in RECIPES:
        return [{"field":"recipe_id", "code":"pt_unknown_recipe"}]
    errors = []
    _differences(raw, template(raw["recipe_id"]), "manifest", errors)
    for video in raw.get("videos", []):
        errors.extend(video_errors(video))
    if len(canonical(raw)) > MAX_MANIFEST_BYTES:
        errors.append({"field":"manifest", "code":"pt_manifest_limit"})
    if sum(f.get("bytes", 0) for f in raw.get("files", [])) > MAX_PACKAGE_BYTES:
        errors.append({"field":"files", "code":"pt_package_limit"})
    return errors


def validate(raw):
    errors = diagnose(raw)
    if errors:
        raise ValueError("pt_recipe_invalid: " + json.dumps(errors[:100], ensure_ascii=False))
    # Store and render only the exact pinned bytes, even when JSON transport normalized numbers.
    return template(raw["recipe_id"])


def alignment_errors(video, stage):
    errors = []
    for s in video["scenes"]:
        try:
            a = json.loads((Path(stage) / s["alignment"]).read_text())
            chars, starts, ends = a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]
            if "".join(chars) != s["spoken"] or not 0 < len(chars) == len(starts) == len(ends):
                raise ValueError("pt_alignment_text")
            if any(type(n) not in (int, float) for pair in (starts, ends) for n in pair):
                raise ValueError("pt_alignment_bounds")
            if any(not 0 <= x <= y <= s["audio_duration_seconds"] + .002 for x, y in zip(starts, ends)) or any(x > y for x, y in zip(starts, starts[1:])):
                raise ValueError("pt_alignment_bounds")
        except (ValueError, KeyError, TypeError, OSError) as e:
            errors.append({"field":s["line"], "code":str(e) if str(e).startswith("pt_") else "pt_alignment_json"})
    return errors


def validate_request(raw, stage=None):
    if not isinstance(raw, dict) or set(raw) != {"manifest", "video"}:
        raise ValueError("pt_request_invalid")
    manifest = validate(raw["manifest"])
    if raw["video"] not in manifest["videos"]:
        raise ValueError("pt_request_video")
    if stage is not None:
        errors = alignment_errors(raw["video"], stage)
        if errors:
            raise ValueError(errors[0]["code"])
    return raw


def validate_command(raw):
    from contract import validate_command as legacy
    keys(raw, {"schema_version", "delivery_id", "operation", "payload"}, {"schema_version", "delivery_id", "operation", "payload"})
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1 or str(uuid.UUID(raw["delivery_id"])) != raw["delivery_id"]:
        raise ValueError("pt_command_invalid")
    op, p = raw["operation"], raw["payload"]
    if op == "register_recipe":
        validate(p); return raw
    if op == "self_check":
        keys(p, {"contract_id"}, {"contract_id"})
        if p["contract_id"] != CONTRACT_ID:
            raise ValueError("pt_contract_invalid")
        return raw
    if op == "trial":
        allowed = {"recipe_id", "version", "video_id", "preflight_event_id"}
        keys(p, allowed, allowed)
        if str(uuid.UUID(p["preflight_event_id"])) != p["preflight_event_id"]:
            raise ValueError("pt_preflight_required")
        if (p["recipe_id"], p["version"], p["video_id"]) != (TRIAL["recipe_id"], VERSION, TRIAL["video_id"]):
            raise ValueError("pt_single_hu_trial_only")
        return raw
    if op == "start_series":
        allowed = {"recipe_id", "version", "preflight_event_id", "approval"}
        keys(p, allowed, allowed)
        if p["version"] != VERSION or p["recipe_id"] not in RECIPES or str(uuid.UUID(p["preflight_event_id"])) != p["preflight_event_id"]:
            raise ValueError("pt_series_preflight_required")
        a = p["approval"]
        need = {"approval_id", "recipe_sha256", "trial_receipt_sha256", "approved_at", "owner_authorized"}
        keys(a, need, need)
        if (str(uuid.UUID(a["approval_id"])) != a["approval_id"] or a["owner_authorized"] is not True or type(a["approved_at"]) is not int
                or a["recipe_sha256"] != digest(RECIPES[p["recipe_id"]]) or not re.fullmatch(r"[a-f0-9]{64}", str(a["trial_receipt_sha256"]))):
            raise ValueError("pt_owner_trial_approval_required")
        return raw
    return legacy(raw)


def contract_export():
    approval = {"approval_id":"UUID", "recipe_sha256":"canonical SHA256 of this topic's exact recipe",
        "trial_receipt_sha256":"canonical SHA256 of the archived HU ielts-iras trial receipt (from the completed trial job)",
        "approved_at":"UTC epoch seconds of the owner approval", "owner_authorized":True}
    return {"contract_id":CONTRACT_ID, "renderer":RENDERER, "schema_version":1, "version":VERSION,
        "contract_sha256":CONTRACT_SHA256, "validator_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "campaign_id":CONTRACT["campaign_id"], "package_sha256":CONTRACT["package_sha256"],
        "languages":list(LANGUAGES), "excluded_languages":CONTRACT["excluded_languages"], "total_videos":CONTRACT["total_videos"],
        "scenes":SCENES, "recipe_ids":ORDER, "recipe_sha256":{k:digest(v) for k, v in RECIPES.items()}, "trial":TRIAL,
        "input_keys":{"audio":"audio/<language>/<line>", "alignment":"alignment/<language>/<line>"}, "recipe_root":"<recipe_root>/<recipe_id>/v1/<key>",
        "poster_text_decision":"headline, highlight and footer are all displayed (new renderer); short_title is not drawn",
        "safe_zone":SAFE, "body_region":BODY_REGION, "overlay_region":OVERLAY_REGION,
        "opening_exam_name_deadline_seconds":3.0, "feedback_min_seconds":5.0, "black_outro_min_seconds":3.2,
        "percentage_overlay":"IELTS topics only, last exam-poster scene", "percentage_value_allowed":False, "official_exam_score":False,
        "grades_promised":False, "overlay_human_reviewed":False, "slogan_one_line":True,
        "audio_policy":AUDIO_POLICY, "tight_cut":False, "publish":False, "concurrency":1,
        "operations":{
            "register_recipe":{"schema_version":1, "delivery_id":"UUID", "operation":"register_recipe", "payload":"one exact recipe from the pinned contract"},
            "self_check":{"schema_version":1, "delivery_id":"UUID", "operation":"self_check", "payload":{"contract_id":CONTRACT_ID}},
            "trial":{"schema_version":1, "delivery_id":"UUID", "operation":"trial", "payload":{"recipe_id":TRIAL["recipe_id"], "version":VERSION,
                "video_id":TRIAL["video_id"], "preflight_event_id":"UUID of the ACKed aggregate self_check event"}},
            "start_series":{"schema_version":1, "delivery_id":"UUID", "operation":"start_series", "payload":{"recipe_id":"one of recipe_ids, in series_order", "version":VERSION,
                "preflight_event_id":"UUID of the ACKed aggregate self_check event", "approval":approval}}},
        "series_order":ORDER, "trial_in_series":"the ielts-iras series starts at cursor 1 and never renders the archived HU trial again",
        "preflight_required":"ten exact recipes, 260 videos each validated by the pinned image, every clip/alignment size and hash, all unique clips decoded, per-language glyphs, reviewed image and disk; ACK before trial or series",
        "archive_overwrite":False, "narration_regenerate":False, "social_publishing":False}
