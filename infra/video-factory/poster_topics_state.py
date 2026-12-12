"""Durable ACK, single HU trial and owner-approval gates for the ten poster-topics recipes."""
import json
import time
import uuid

import poster_topics as ex
from contract import canonical, digest


def tables(db):
    db.execute("CREATE TABLE IF NOT EXISTS poster_topics_checks(event_id TEXT PRIMARY KEY,report TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS poster_topics_gates(job_id TEXT PRIMARY KEY,event_id TEXT NOT NULL,approval TEXT)")


def record(state, report):
    with state.transaction() as db:
        before = db.execute("SELECT COALESCE(MAX(rowid),0) FROM outbox").fetchone()[0]
        state.emit(db, "self_check", ex.CONTRACT_ID, report)
        row = db.execute("SELECT id FROM outbox WHERE rowid>? ORDER BY rowid DESC LIMIT 1", (before,)).fetchone()
        db.execute("INSERT INTO poster_topics_checks VALUES(?,?)", (row["id"], canonical(report).decode()))
        return row["id"]


def gate(state, db, event_id, image=None):
    row = db.execute("SELECT c.report,o.sent FROM poster_topics_checks c JOIN outbox o ON o.id=c.event_id WHERE c.event_id=?", (event_id,)).fetchone()
    if not row or row["sent"] != 1:
        raise ValueError("pt_preflight_ack_required")
    report = json.loads(row["report"])
    evidence = report.get("renderer_validation", [])
    if (report.get("ok") is not True or report.get("contract_sha256") != ex.CONTRACT_SHA256
            or report.get("contract_export_sha256") != digest(ex.contract_export()) or len(report.get("recipe_hashes", {})) != len(ex.ORDER) or report.get("skipped_checks") != []
            or len(evidence) != len(ex.ORDER) or any(e.get("ok") is not True or e.get("errors") != [] or e.get("image") != report.get("image")
                or e.get("contract_sha256") != ex.CONTRACT_SHA256 or e.get("validator_sha256") != ex.contract_export()["validator_sha256"]
                or e.get("recipe_sha256") != digest(ex.template(rid)) or e.get("videos_validated") != len(ex.template(rid)["videos"]) for rid, e in zip(ex.ORDER, evidence))):
        raise ValueError("pt_preflight_failed")
    if image is not None and report.get("image") != image:
        raise ValueError("pt_preflight_failed")
    for rid in ex.ORDER:
        rec = db.execute("SELECT hash FROM recipes WHERE id=? AND version=?", (rid, ex.VERSION)).fetchone()
        if not rec or rec["hash"] != report["recipe_hashes"].get(rid) or rec["hash"] != digest(ex.template(rid)):
            raise ValueError("pt_preflight_stale")
    return report


def trial_receipt(state, db):
    row = db.execute("SELECT trial_receipt FROM jobs WHERE recipe=? AND version=? AND mode='trial' AND status='completed'", (ex.TRIAL["recipe_id"], ex.VERSION)).fetchone()
    if not row or not row["trial_receipt"]:
        raise ValueError("pt_verified_hu_trial_required")
    receipt = json.loads(row["trial_receipt"])
    if state.archive is None or not state.archive.verify(receipt):
        raise ValueError("pt_trial_archive_unverified")
    return receipt


def approval_check(state, db, manifest, approval):
    if (approval is None or approval.get("owner_authorized") is not True or approval.get("recipe_sha256") != digest(manifest)
            or approval.get("trial_receipt_sha256") != digest(trial_receipt(state, db))):
        raise ValueError("pt_owner_trial_approval_required")
    if type(approval["approved_at"]) is not int or not 0 < approval["approved_at"] <= int(time.time()) + 60:
        raise ValueError("pt_approval_time")


def start(state, db, p, mode):
    if mode not in ("trial", "series"):
        raise ValueError("pt_mode_invalid")
    row = db.execute("SELECT manifest FROM recipes WHERE id=? AND version=?", (p["recipe_id"], p["version"])).fetchone()
    if not row:
        raise ValueError("recipe_not_registered")
    manifest = ex.validate(json.loads(row["manifest"]))
    gate(state, db, p["preflight_event_id"])
    approval = p.get("approval")
    if mode == "trial":
        if (p["recipe_id"], p.get("video_id")) != (ex.TRIAL["recipe_id"], ex.TRIAL["video_id"]):
            raise ValueError("pt_single_hu_trial_only")
        cursor = [v["video_id"] for v in manifest["videos"]].index(ex.TRIAL["video_id"])
    else:
        approval_check(state, db, manifest, approval)
        position = ex.ORDER.index(p["recipe_id"])
        for previous in ex.ORDER[:position]:
            if not db.execute("SELECT 1 FROM jobs WHERE recipe=? AND version=? AND mode='series' AND status='completed'", (previous, ex.VERSION)).fetchone():
                raise ValueError("pt_prior_topic_required")
        # The archived HU trial is index 0 of the first topic; it is never rendered twice.
        cursor = 1 if manifest["videos"][0]["video_id"] == ex.TRIAL["video_id"] else 0
    db.execute("INSERT OR IGNORE INTO jobs(id,recipe,version,mode,status,cursor) VALUES(?,?,?,?,?,?)",
        (str(uuid.uuid4()), p["recipe_id"], ex.VERSION, mode, "queued", cursor))
    job = db.execute("SELECT id,status FROM jobs WHERE recipe=? AND version=? AND mode=?", (p["recipe_id"], ex.VERSION, mode)).fetchone()
    db.execute("INSERT OR IGNORE INTO poster_topics_gates VALUES(?,?,?)", (job["id"], p["preflight_event_id"], canonical(approval).decode()))
    return dict(job)


def before_render(state, job, config):
    ex.validate(job["manifest"])
    video = job["manifest"]["videos"][job["cursor"]]
    if job["mode"] == "trial" and video["video_id"] != ex.TRIAL["video_id"]:
        raise ValueError("pt_single_hu_trial_only")
    if job["mode"] == "series" and video["video_id"] == ex.TRIAL["video_id"]:
        raise ValueError("pt_trial_not_rendered_again")
    with state.transaction() as db:
        row = db.execute("SELECT * FROM poster_topics_gates WHERE job_id=?", (job["id"],)).fetchone()
        if not row:
            raise ValueError("pt_preflight_ack_required")
        gate(state, db, row["event_id"], config["renderers"][ex.RENDERER]["image"])
        if job["mode"] == "series":
            approval_check(state, db, job["manifest"], json.loads(row["approval"]))
    from storage import safe_path
    from poster_topics_preflight import input_check
    root = safe_path(config["recipe_root"], job["manifest"]["recipe_id"] + "/" + ex.VERSION)
    if not input_check(root, job["manifest"], video)["ok"]:
        raise ValueError("pt_render_input_check_failed")
