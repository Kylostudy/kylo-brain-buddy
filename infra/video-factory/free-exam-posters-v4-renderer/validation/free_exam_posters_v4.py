"""Additive exact 189-video poster campaign on the owner-approved v3 look; v1/v3 recipes, receipts and archives stay unchanged."""
import hashlib
import json
import re
import uuid
from pathlib import Path

from contract import canonical, digest, keys, MAX_MANIFEST_BYTES, MAX_PACKAGE_BYTES

RENDERER = "free-exam-posters-v4"
CONTRACT_ID = "kylo-free-exam-posters-20261207-v4"
VERSION = "v4"
HERE = Path(__file__).parent
CONTRACT_PATH = HERE / "free-exam-posters-v4-contract.json"
CONTRACT_SHA256 = "62eb6e0a802f70d7f20a417d74928249c6daf1155649dfa6106ef74ba82a1bd1"
if hashlib.sha256(CONTRACT_PATH.read_bytes()).hexdigest() != CONTRACT_SHA256:
    raise RuntimeError("fep_contract_checksum")
CONTRACT = json.loads(CONTRACT_PATH.read_text())
RECIPES = {r["recipe_id"]:r for r in CONTRACT["recipes"]}
DAYS = tuple(range(1, 8))
LANGUAGES = tuple(CONTRACT["languages"])
SCENES = [f"free-exam-poster-{i:02d}-v4" for i in DAYS]
# The archived owner-approved v3 HU IELTS trial is Monday's first video; it is never rendered again.
REUSED = dict(CONTRACT["reused_trial"])
IDENTITIES = CONTRACT["identities"]
SLOGAN_FIELD = re.compile(r"manifest\.videos\[\d+\]\.brand_slogan")
RULES = CONTRACT["rules"]
AUDIO_POLICY = RULES["audio_policy"]
SAFE = {"left":65, "right":950, "top":231, "bottom":1459}
TITLE_REGION = {"left":65, "right":950, "top":231, "bottom":395}
BODY_REGION = {"left":85, "right":930, "top":250, "bottom":1370}
OVERLAY_REGION = {"left":85, "right":930, "top":1000, "bottom":1370}
PCT = re.compile(r"[0-9０-９٠-٩]\s*[%٪％]")


def recipe_id(day):
    return f"free-exam-posters-20261207-{day:02d}-v4"


def targeted(raw):
    return isinstance(raw, dict) and (raw.get("renderer") == RENDERER or raw.get("recipe_id") in RECIPES)


def template(day):
    if day not in DAYS:
        raise ValueError("fep_unknown_day")
    return json.loads(json.dumps(RECIPES[recipe_id(day)]))


def _differences(value, expected, field, errors):
    if type(value) is not type(expected):
        errors.append({"field":field, "code":"fep_type_mismatch"}); return
    if isinstance(expected, dict):
        for key in sorted(set(value) | set(expected)):
            if key not in value or key not in expected:
                errors.append({"field":field + "." + key, "code":"fep_field_mismatch"})
            else:
                _differences(value[key], expected[key], field + "." + key, errors)
    elif isinstance(expected, list):
        if len(value) != len(expected):
            errors.append({"field":field, "code":"fep_list_length"})
        for i, (a, b) in enumerate(zip(value, expected)):
            _differences(a, b, f"{field}[{i}]", errors)
    elif value != expected:
        error = {"field":field, "code":"fep_approved_value_mismatch"}
        # Only this public branding field may include received text; other inputs stay redacted.
        if SLOGAN_FIELD.fullmatch(field) and isinstance(value, str) and len(value) <= 80:
            error.update(expected=expected, received=value)
        errors.append(error)


def video_errors(video):
    errors = []
    def err(code):
        errors.append({"field":video.get("video_id", "video"), "code":code})
    scenes = video.get("scenes", [])
    if len(scenes) not in (5, 6) or video.get("frames") != sum(s.get("frames", 0) for s in scenes):
        err("fep_scene_frames")
    if video.get("duration_ms") != round(video.get("frames", 0) * 1000 / 30):
        err("fep_duration")
    if video.get("opening_exam_name_end_seconds") is None or video["opening_exam_name_end_seconds"] > 3:
        err("fep_opening_name_after_3s")
    if len(scenes) >= 3 and (scenes[2]["line"] != "value-03" or scenes[2]["frames"] < RULES["feedback_min_frames"] or not scenes[2]["overlay"]):
        err("fep_feedback_overlay")
    if scenes and (scenes[-1]["line"] != "brand-01" or scenes[-1]["frames"] < RULES["black_outro_min_frames"]):
        err("fep_black_outro")
    if scenes and scenes[-2]["visual"] != "gold-dog-cta":
        err("fep_gold_cta")
    for s in scenes:
        if s.get("audio_duration_seconds", 0) > s.get("frames", 0) / 30 + .002:
            err("fep_audio_exceeds_scene")
        if PCT.search(s.get("display", "") + " " + " ".join(s.get("overlay") or [])):
            err("fep_invented_percentage")
    return errors


def diagnose(raw):
    if not isinstance(raw, dict):
        return [{"field":"manifest", "code":"fep_object_required"}]
    day = raw.get("day_index")
    if raw.get("recipe_id") not in RECIPES or day not in DAYS:
        return [{"field":"recipe_id", "code":"fep_unknown_recipe"}]
    errors = []
    _differences(raw, template(day), "manifest", errors)
    for video in raw.get("videos", []):
        errors.extend(video_errors(video))
    if len(canonical(raw)) > MAX_MANIFEST_BYTES:
        errors.append({"field":"manifest", "code":"fep_manifest_limit"})
    if sum(f.get("bytes", 0) for f in raw.get("files", [])) > MAX_PACKAGE_BYTES:
        errors.append({"field":"files", "code":"fep_package_limit"})
    return errors


def validate(raw):
    errors = diagnose(raw)
    if errors:
        raise ValueError("fep_recipe_invalid: " + json.dumps(errors[:100], ensure_ascii=False))
    return raw


def alignment_errors(video, stage):
    errors = []
    for s in video["scenes"]:
        try:
            a = json.loads((Path(stage) / s["alignment"]).read_text())
            chars, starts, ends = a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]
            if "".join(chars) != s["spoken"] or not 0 < len(chars) == len(starts) == len(ends):
                raise ValueError("fep_alignment_text")
            if any(type(n) not in (int, float) for pair in (starts, ends) for n in pair):
                raise ValueError("fep_alignment_bounds")
            if any(not 0 <= x <= y <= s["audio_duration_seconds"] + .002 for x, y in zip(starts, ends)) or any(x > y for x, y in zip(starts, starts[1:])):
                raise ValueError("fep_alignment_bounds")
        except (ValueError, KeyError, TypeError, OSError) as e:
            errors.append({"field":s["line"], "code":str(e) if str(e).startswith("fep_") else "fep_alignment_json"})
    return errors


def validate_request(raw, stage=None):
    if not isinstance(raw, dict) or set(raw) != {"manifest", "video"}:
        raise ValueError("fep_request_invalid")
    validate(raw["manifest"])
    if raw["video"] not in raw["manifest"]["videos"]:
        raise ValueError("fep_request_video")
    if stage is not None:
        errors = alignment_errors(raw["video"], stage)
        if errors:
            raise ValueError(errors[0]["code"])
    return raw


def validate_command(raw):
    from contract import validate_command as legacy
    keys(raw, {"schema_version", "delivery_id", "operation", "payload"}, {"schema_version", "delivery_id", "operation", "payload"})
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1 or str(uuid.UUID(raw["delivery_id"])) != raw["delivery_id"]:
        raise ValueError("fep_command_invalid")
    op, p = raw["operation"], raw["payload"]
    if op == "register_recipe":
        validate(p); return raw
    if op == "self_check":
        keys(p, {"contract_id"}, {"contract_id"})
        if p["contract_id"] != CONTRACT_ID:
            raise ValueError("fep_contract_invalid")
        return raw
    if op == "trial":
        raise ValueError("fep_v4_series_only")
    if op == "start_series":
        allowed = {"recipe_id", "version", "preflight_event_id", "approval"}
        keys(p, allowed, allowed)
        if p["version"] != VERSION or p["recipe_id"] not in RECIPES or str(uuid.UUID(p["preflight_event_id"])) != p["preflight_event_id"]:
            raise ValueError("fep_series_preflight_required")
        approval = p["approval"]
        keys(approval, {"approval_id", "recipe_sha256", "trial_receipt_sha256", "approved_at", "owner_authorized"}, {"approval_id", "recipe_sha256", "trial_receipt_sha256", "approved_at", "owner_authorized"})
        if (str(uuid.UUID(approval["approval_id"])) != approval["approval_id"] or approval["owner_authorized"] is not True or type(approval["approved_at"]) is not int
                or approval["recipe_sha256"] != digest(RECIPES[p["recipe_id"]]) or not re.fullmatch(r"[a-f0-9]{64}", str(approval["trial_receipt_sha256"]))):
            raise ValueError("fep_owner_trial_approval_required")
        return raw
    return legacy(raw)


def contract_export():
    approval = {"approval_id":"UUID", "recipe_sha256":"canonical SHA256 of this day's exact recipe", "trial_receipt_sha256":"canonical SHA256 of the archived v3 HU trial receipt",
        "approved_at":"UTC epoch seconds of the owner approval", "owner_authorized":True}
    return {"contract_id":CONTRACT_ID, "renderer":RENDERER, "schema_version":1, "version":VERSION,
        "contract_sha256":CONTRACT_SHA256, "validator_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "campaign_id":CONTRACT["campaign_id"], "package_sha256":CONTRACT["package_sha256"],
        "languages":list(LANGUAGES), "total_videos":189, "new_renders":188, "scenes":SCENES,
        "recipe_ids":list(RECIPES), "recipe_sha256":{k:digest(v) for k, v in RECIPES.items()}, "reused_trial":REUSED,
        "input_keys":{"audio":"audio/<language>/<line>", "alignment":"alignment/<language>/<line>"}, "recipe_root":"<recipe_root>/<recipe_id>/v4/<key>",
        "safe_zone":SAFE, "title_region":TITLE_REGION, "body_region":BODY_REGION, "overlay_region":OVERLAY_REGION,
        "opening_exam_name_deadline_seconds":3.0, "feedback_min_seconds":5.0, "black_outro_min_seconds":3.2,
        "percentage_value_allowed":False, "official_exam_score":False, "overlay_human_reviewed":False, "slogan_one_line":True,
        "audio_policy":AUDIO_POLICY, "tight_cut":False, "publish":False, "concurrency":1, "batch_size":5,
        "operations":{
            "register_recipe":{"schema_version":1, "delivery_id":"UUID", "operation":"register_recipe", "payload":"one exact recipe from the pinned contract"},
            "self_check":{"schema_version":1, "delivery_id":"UUID", "operation":"self_check", "payload":{"contract_id":CONTRACT_ID}},
            "start_series":{"schema_version":1, "delivery_id":"UUID", "operation":"start_series", "payload":{"recipe_id":"one of recipe_ids, in series_order", "version":VERSION,
                "preflight_event_id":"UUID of the ACKed aggregate self_check event", "approval":approval}}},
        "series_order":list(RECIPES), "trial_in_series":"Monday index 0 is the archived v3 HU trial; the series starts at cursor 1 and never renders it again",
        "preflight_required":"seven exact recipes, 189 videos each validated by the pinned image, every clip/alignment size and hash, all 378 unique clips decoded, per-language font stacks and glyphs, reviewed image and disk; ACK before series",
        "archive_overwrite":False, "narration_regenerate":False, "social_publishing":False}
