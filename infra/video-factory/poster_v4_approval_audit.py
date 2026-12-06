"""Standalone read-only owner-approval evidence; never install or start production."""
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time
from types import SimpleNamespace

import free_exam_posters_v4 as ex
import free_exam_posters_v4_state as gates
from contract import canonical, digest
from storage import LocalArchive

EVENT = "b3ff2125-9940-4b4a-af85-33208315bc58"
DELIVERY = "397e1623-dd64-46de-a6f6-728e4d108e80"
SENT_RECEIPT = "8a743b15b3fe4682e67c88507eb791e6503139c14e8b9ead45aed32f6268f3db"
SENT_RECIPE = "748aae37a740760a56083502e4c70cabed1a02c280b390aa5983fe0e2f1c8f52"
APPROVED_AT = 1796580960
EXPECTED_IMAGE = "sha256:93daf9d89b200a05415af9cc5e281a7747505be1e0175703d5506230b66f7c14"


def probe(fn):
    try:
        fn()
        return {"ok": True}
    except Exception as error:
        # No exception text, paths, config, URLs or command payloads are exported.
        code = str(error) if isinstance(error, ValueError) else ""
        return {"ok": False, "exception": type(error).__name__,
                "code": code if re.fullmatch(r"fep_[a-z_]+", code) else "check_unavailable"}


def public_receipt(value):
    """Fail closed rather than silently redact a receipt and call its hash original."""
    keys = {"schema_version", "storage_type", "object_key", "sha256", "bytes", "media", "read_root",
            "waveform", "layout", "tight_cut", "language", "original_audio_sha256", "unchanged_clips",
            "speech_speed", "similarity", "gain", "relative_error", "reference_samples", "actual_samples",
            "sample_rate", "comparison_start_ms", "frames", "all_frames_checked", "safe_zone",
            "layout_sha256", "left", "right", "top", "bottom", "full_decode", "audio_present",
            "width", "height", "duration_ms", "free_exam_poster_v3"}
    lines = {s["line"] for s in ex.template(1)["videos"][0]["scenes"]}

    def safe(item):
        if isinstance(item, dict):
            return all(k in keys | lines and safe(v) for k, v in item.items())
        if isinstance(item, list):
            return all(safe(v) for v in item)
        if item is None or type(item) in (bool, int, float):
            return True
        return isinstance(item, str) and (item in {"local", "hu", "brain-archive", ex.REUSED["object_key"]}
                                         or re.fullmatch(r"[a-f0-9]{64}", item) is not None)

    return safe(value)


def audit(db, archive, now=None, image=EXPECTED_IMAGE):
    """Use a caller-owned read-only snapshot, with the installed gate as authority."""
    now = int(time.time()) if now is None else now
    state = SimpleNamespace(archive=archive)
    r = ex.REUSED
    trials = db.execute("SELECT id,trial_receipt FROM jobs WHERE recipe=? AND version=? AND mode='trial' AND status='completed'",
                        (r["recipe_id"], r["version"])).fetchall()
    report = {"observed_at": now, "read_only": True, "production_started_by_audit": False,
              "contract_sha256": ex.CONTRACT_SHA256, "reused_media": r,
              "trial_rows": len(trials), "sent_trial_receipt_sha256": SENT_RECEIPT}
    receipt = None
    if len(trials) == 1 and trials[0]["trial_receipt"]:
        raw = trials[0]["trial_receipt"]
        try:
            receipt = json.loads(raw)
            report["trial"] = {"job_id": trials[0]["id"], "canonical_sha256": digest(receipt),
                               "stored_text_sha256": hashlib.sha256(raw.encode()).hexdigest(),
                               "sent_hash_matches": digest(receipt) == SENT_RECEIPT,
                               "object_key_matches": receipt.get("object_key") == r["object_key"],
                               "media_sha256_matches": receipt.get("sha256") == r["sha256"],
                               "bytes_match": receipt.get("bytes") == r["bytes"]}
            if public_receipt(receipt):
                report["trial"]["original_stored_json"] = raw
                report["trial"]["canonical_json"] = canonical(receipt).decode()
                report["trial"]["full_receipt_exported"] = True
            else:
                report["trial"]["full_receipt_exported"] = False
                report["trial"]["export_blocker"] = "receipt_contains_unreviewed_fields_or_values"
        except (ValueError, TypeError, AttributeError):
            report["trial_parse_error"] = True
    report["archived_trial_gate"] = probe(lambda: gates.trial_receipt(state, db))
    def verify_archive():
        if receipt is None:
            raise ValueError("fep_verified_hu_trial_required")
        if not archive.verify(receipt):
            raise ValueError("fep_trial_archive_unverified")
    report["independent_archive_readback"] = probe(verify_archive)
    report["preflight_gate"] = probe(lambda: gates.gate(state, db, EVENT, image))
    command = db.execute("SELECT result FROM commands WHERE id=?", (DELIVERY,)).fetchone()
    rejected = False
    if command:
        result = json.loads(command["result"])
        rejected = result.get("ok") is False and result.get("error") == "fep_owner_trial_approval_required"
    report["rejected_delivery"] = {"id": DELIVERY, "persisted": command is not None,
                                   "expected_rejection_matches": rejected}
    days = []
    for day in ex.DAYS:
        manifest = ex.template(day)
        expected = digest(manifest)
        stored = db.execute("SELECT hash,manifest FROM recipes WHERE id=? AND version=?",
                            (ex.recipe_id(day), ex.VERSION)).fetchone()
        jobs = [dict(row) for row in db.execute("SELECT id,status,cursor,attempts FROM jobs WHERE recipe=? AND version=? AND mode='series'",
                                               (ex.recipe_id(day), ex.VERSION))]
        # Only Monday's payload is provided. Other days are explicitly proposals,
        # not claims about authorizations received or permission to start now.
        approval = {"owner_authorized": True, "recipe_sha256": SENT_RECIPE if day == 1 else expected,
                    "trial_receipt_sha256": SENT_RECEIPT, "approved_at": APPROVED_AT}
        conditions = {"approval_present": True, "owner_authorized": approval["owner_authorized"] is True,
                      "recipe_sha256_matches": approval["recipe_sha256"] == expected,
                      "trial_receipt_sha256_matches": receipt is not None and digest(receipt) == SENT_RECEIPT,
                      "approved_at_integer": type(APPROVED_AT) is int,
                      "approved_at_in_range": 0 < APPROVED_AT <= now + 60,
                      "registered_recipe_hash_matches": stored is not None and stored["hash"] == expected,
                      "registered_manifest_matches": stored is not None and digest(json.loads(stored["manifest"])) == expected}
        row = {"day": day, "recipe_id": ex.recipe_id(day), "expected_recipe_sha256": expected,
               "approval_evidence": "reported_monday_fields" if day == 1 else "proposed_per_day_binding_not_received",
               "conditions": conditions, "all_failed_conditions": [key for key, value in conditions.items() if not value],
               "installed_approval_check": probe(lambda: gates.approval_check(state, db, manifest, approval)),
               "series_jobs": jobs,
               "prior_days_completed": all(db.execute("SELECT 1 FROM jobs WHERE recipe=? AND version=? AND mode='series' AND status='completed'",
                                                       (ex.recipe_id(previous), ex.VERSION)).fetchone() for previous in range(1, day))}
        days.append(row)
    report["days"] = days
    report["rejected_delivery"]["monday_series_job_absent"] = not days[0]["series_jobs"]
    report["rejected_delivery"]["no_series_job_evidence_confirmed"] = rejected and not days[0]["series_jobs"]
    report["continuation"] = {"automatic_retry": False, "reused_trial_must_never_render": True,
                              "same_delivery_replays_rejection": rejected,
                              "action": "hold_for_review_of_original_receipt_and_owner_binding",
                              "new_delivery_only_after_corrected_authorization_and_confirmed_no_series_job": True}
    report["not_available_from_request"] = ["original_command_payload", "approval_id", "received_approvals_for_days_2_to_7"]
    return report


def main():
    config = json.loads(Path("/etc/kylo-video-factory/config.json").read_text())
    path = Path(config["work_root"]) / "state.sqlite3"
    archive = LocalArchive.__new__(LocalArchive)  # Constructor creates directories: deliberately never call it.
    archive.root = Path(config["archive_root"]).resolve()
    archive.read_roots = {}
    for alias, root in config.get("read_roots", {}).items():
        if alias != "brain-archive" or Path(root).is_symlink():
            raise ValueError("unsafe_read_alias")
        archive.read_roots[alias] = Path(root).resolve()
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        image = config.get("renderers", {}).get(ex.RENDERER, {}).get("image")
        report = audit(db, archive, image=image)
        report["configured_image_matches"] = image == EXPECTED_IMAGE
        report["installed_files"] = {name: hashlib.sha256((Path(gates.__file__).parent / name).read_bytes()).hexdigest()
                                     for name in ("free_exam_posters_v4_state.py", "free-exam-posters-v4-contract.json")}
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(json.dumps({"read_only": True, "audit_unavailable": type(error).__name__}))
        raise SystemExit(1)