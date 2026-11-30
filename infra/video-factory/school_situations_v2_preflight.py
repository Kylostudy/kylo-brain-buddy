"""One read-only v2 preflight for all four school-situation topics (trig reported as pending).

Returns every input/host error and every skipped check in one report; it never
renders, registers, narrates or starts anything.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import school_situations_v2 as ex
import school_situations_v2_media as media

CODES = {"FileNotFoundError", "PermissionError", "ValueError", "KeyError", "CalledProcessError", "TimeoutExpired", "JSONDecodeError", "OSError"}


def _detail(error, stage):
    name = type(error).__name__
    out = {"stage": stage, "exception": name if name in CODES else "Exception"}
    if isinstance(error, ValueError) and re.fullmatch(r"school_[a-z0-9_]+", str(error)):
        out["reason"] = str(error)
    return out


def _paths(root, exam, registered):
    if registered:
        base = Path(root) / ex.recipe_id(exam) / ex.VERSION
        return {f["key"]: base / f["key"] for f in ex.APPROVED["topics"][exam]["files"]}
    base = Path(root) / exam
    names = {ex.audio_key(exam): "narration." + ex.audio_key(exam)[-3:], "timing/alignment-json": "alignment.json", "timing/timeline-json": "timeline.json"}
    return {k: base / v for k, v in names.items()}


def check_exam(root, exam, registered):
    spec = ex.APPROVED["topics"][exam]
    if exam not in ex.READY:
        return {"topic": exam, "recipe_id": ex.recipe_id(exam), "scene": "school-situation-%s-hu-v2" % exam, "checked": [],
            "errors": [{"field": exam, "code": spec["pending"]["code"]}], "skipped_checks": ["input_checksums", "staged_timeline",
            "full_audio_decode", "audio_duration", "alignment"], "pending": True, "ok": False}
    t = spec["timeline"]
    row = {"topic": exam, "recipe_id": ex.recipe_id(exam), "scene": "school-situation-%s-hu-v2" % exam, "checked": [], "errors": [], "skipped_checks": []}
    row["errors"] += ex.timeline_errors(exam, t) + ex.screen_errors(exam)
    row["min_screen_text_px"] = min(s["min_text_px"] for s in spec["screens"])
    if not row["errors"]:
        row["checked"] += ["sceneFrames", "outro_frames", "gold_then_black_outro", "full_narration_protection", "subtitle_claims"]
    paths = _paths(root, exam, registered)
    for f in spec["files"]:
        stage = "input_checksum"
        try:
            p = paths[f["key"]]
            if p.is_symlink():
                raise ValueError("school_symlink_input")
            data = p.read_bytes()
            if len(data) != f["bytes"] or hashlib.sha256(data).hexdigest() != f["sha256"]:
                raise ValueError("school_input_checksum_mismatch")
        except (OSError, ValueError) as error:
            row["errors"].append({"field": exam + "." + f["key"], "code": "school_input_invalid", **_detail(error, stage)})
    if not any(e["code"] == "school_input_invalid" for e in row["errors"]):
        row["checked"].append("input_checksums")
        stage = "staged_timeline"
        try:
            if json.loads(paths["timing/timeline-json"].read_text()) != t:
                raise ValueError("school_timeline_file_mismatch")
            row["checked"].append("staged_timeline")
            stage = "full_audio_decode"
            measured = media.duration(paths[ex.audio_key(exam)])
            row["checked"].append("full_audio_decode")
            stage = "audio_duration"
            if abs(measured["seconds"] - t["audio_duration_seconds"]) > .002:
                raise ValueError("school_audio_duration_mismatch")
            row["audio_measurement"] = {k: measured[k] for k in ("samples", "sample_rate", "channels")}
            row["checked"].append("audio_duration")
            stage = "alignment"
            a = json.loads(paths["timing/alignment-json"].read_text())
            chars, s, e = a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]
            if not len(chars) == len(s) == len(e) or any(not 0 <= x <= y <= measured["seconds"] + .002 for x, y in zip(s, e)) or any(x > y for x, y in zip(s, s[1:])):
                raise ValueError("school_alignment_invalid")
            row["checked"].append("alignment")
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            row["errors"].append({"field": exam + ".audio_alignment", "code": "school_audio_or_timing_invalid", **_detail(error, stage)})
    row["skipped_checks"] = [n for n in ("input_checksums", "staged_timeline", "full_audio_decode", "audio_duration", "alignment") if n not in row["checked"]]
    row["ok"] = not row["errors"]
    return row


def run(root, config=None, registered=False):
    report = {"contract_id": ex.CONTRACT_ID, "renderer": ex.RENDERER, "contract": ex.contract_export()["contract_sha256"],
        "approved_inputs_sha256": ex.contract_export()["approved_inputs_sha256"], "topics": [], "errors": [], "skipped_checks": [],
        "image": None, "render_started": False, "tts_calls": 0}
    report["topics"] = [check_exam(root, e, registered) for e in ex.TOPICS]
    report["input_ok"] = all(r["ok"] for r in report["topics"] if not r.get("pending"))
    report["pending_topics"] = [r["topic"] for r in report["topics"] if r.get("pending")]
    if config is None:
        report["skipped_checks"] += ["reviewed_config_match", "installed_renderer_digest", "host_disk_space", "legacy_full_self_check"]
    else:
        stage = "reviewed_config_match"
        try:
            c = json.loads(Path(config).read_text())
            reviewed = json.loads((Path(config).parent / "reviewed-renderers.json").read_text())
            r = c["renderers"][ex.RENDERER]
            if r != reviewed.get(ex.RENDERER) or r.get("reviewed") is not True or r.get("scenes") != ex.SCENES or not re.fullmatch(r"sha256:[a-f0-9]{64}", r.get("image", "")):
                raise ValueError("school_renderer_binding")
            stage = "installed_renderer_digest"
            if subprocess.check_output(["docker", "image", "inspect", "--format", "{{.Id}}", r["image"]], timeout=30, text=True).strip() != r["image"]:
                raise ValueError("school_renderer_digest")
            report["image"] = r["image"]
            stage = "host_disk_space"
            for key in ("work_root", "archive_root"):
                d = shutil.disk_usage(c[key])
                if d.free < c["min_free_bytes"] or d.used / d.total > c["max_disk_fraction"]:
                    raise ValueError("school_low_disk")
            stage = "legacy_full_self_check"
            from universal_runtime import self_check
            report["legacy_self_check"] = self_check(c)
            if not report["legacy_self_check"].get("ok"):
                raise ValueError("school_legacy_self_check_failed")
        except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
            report["errors"].append({"field": "host", "code": "school_host_check_failed", **_detail(error, stage)})
    report["skipped_checks"] += ["VPS_composition_frame_QA", "decoded_output_waveform", "archived_MP4_readback", "KyLogic_ack"]
    report["preparation_ok"] = report["input_ok"] and not report["errors"] and report["image"] is not None
    report["ok"] = report["preparation_ok"] and not report["skipped_checks"]
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs")
    parser.add_argument("--config")
    parser.add_argument("--registered", action="store_true")
    a = parser.parse_args()
    print(json.dumps(run(a.inputs, a.config, a.registered), ensure_ascii=False, indent=2))
