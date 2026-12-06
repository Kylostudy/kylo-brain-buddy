"""Durable ACK and archived-Hungarian-trial gates for the seven poster recipes."""
import json
import time
import uuid

import free_exam_posters_v3 as ex
from contract import canonical, digest


def tables(db):
    db.execute("CREATE TABLE IF NOT EXISTS poster_week_v3_checks(event_id TEXT PRIMARY KEY,report TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS poster_week_v3_gates(job_id TEXT PRIMARY KEY,event_id TEXT NOT NULL,approval TEXT)")


def record(state, report):
    with state.transaction() as db:
        before = db.execute("SELECT COALESCE(MAX(rowid),0) FROM outbox").fetchone()[0]
        state.emit(db, "self_check", ex.CONTRACT_ID, report)
        row = db.execute("SELECT id FROM outbox WHERE rowid>? ORDER BY rowid DESC LIMIT 1", (before,)).fetchone()
        db.execute("INSERT INTO poster_week_v3_checks VALUES(?,?)", (row["id"], canonical(report).decode()))
        return row["id"]


def gate(state, db, event_id, image=None):
    row = db.execute("SELECT c.report,o.sent FROM poster_week_v3_checks c JOIN outbox o ON o.id=c.event_id WHERE c.event_id=?", (event_id,)).fetchone()
    if not row or row["sent"] != 1:
        raise ValueError("fep_preflight_ack_required")
    report = json.loads(row["report"])
    evidence = report.get("renderer_validation", [])
    if (report.get("ok") is not True or report.get("contract_sha256") != ex.CONTRACT_SHA256
            or report.get("contract_export_sha256") != digest(ex.contract_export()) or len(report.get("recipe_hashes", {})) != 1
            or len(evidence) != 1 or evidence[0].get("ok") is not True or evidence[0].get("errors") != []
            or evidence[0].get("image") != report.get("image") or evidence[0].get("contract_sha256") != ex.CONTRACT_SHA256
            or evidence[0].get("validator_sha256") != ex.contract_export()["validator_sha256"]
            or evidence[0].get("recipe_sha256") != digest(ex.template(1))):
        raise ValueError("fep_preflight_failed")
    if image is not None and report.get("image") != image:
        raise ValueError("fep_preflight_failed")
    for day in ex.DAYS:
        rec = db.execute("SELECT hash FROM recipes WHERE id=? AND version=?", (ex.recipe_id(day), ex.VERSION)).fetchone()
        if not rec or rec["hash"] != report["recipe_hashes"].get(ex.recipe_id(day)) or rec["hash"] != digest(ex.template(day)):
            raise ValueError("fep_preflight_stale")
    return report


def trial_receipt(state, db):
    row = db.execute("SELECT trial_receipt FROM jobs WHERE recipe=? AND version=? AND mode='trial' AND status='completed'", (ex.TRIAL["recipe_id"], ex.VERSION)).fetchone()
    if not row or not row["trial_receipt"]:
        raise ValueError("fep_verified_hu_trial_required")
    receipt = json.loads(row["trial_receipt"])
    expected = f'{ex.TRIAL["recipe_id"]}/{ex.VERSION}/{ex.TRIAL["video_id"]}'
    if receipt.get("object_key") != expected or state.archive is None or not state.archive.verify(receipt):
        raise ValueError("fep_trial_archive_unverified")
    return receipt


def approval_check(state, db, manifest, approval):
    if (approval is None or approval.get("owner_authorized") is not True or approval.get("recipe_sha256") != digest(manifest)
            or approval.get("trial_receipt_sha256") != digest(trial_receipt(state, db))):
        raise ValueError("fep_owner_trial_approval_required")
    if type(approval["approved_at"]) is not int or not 0 < approval["approved_at"] <= int(time.time()) + 60:
        raise ValueError("fep_approval_time")


def start(state, db, p, mode):
    if mode != "trial":
        raise ValueError("fep_v3_trial_only")
    row = db.execute("SELECT manifest FROM recipes WHERE id=? AND version=?", (p["recipe_id"], p["version"])).fetchone()
    if not row:
        raise ValueError("recipe_not_registered")
    manifest = ex.validate(json.loads(row["manifest"]))
    gate(state, db, p["preflight_event_id"])
    approval = p.get("approval")
    if mode == "trial":
        if (p["recipe_id"], p.get("video_id")) != (ex.TRIAL["recipe_id"], ex.TRIAL["video_id"]):
            raise ValueError("fep_single_hu_ielts_trial_only")
        cursor = [v["video_id"] for v in manifest["videos"]].index(ex.TRIAL["video_id"])
    else:
        approval_check(state, db, manifest, approval)
        trial_receipt(state, db)
        day = manifest["day_index"]
        for previous in range(1, day):
            if not db.execute("SELECT 1 FROM jobs WHERE recipe=? AND version=? AND mode='series' AND status='completed'", (ex.recipe_id(previous), ex.VERSION)).fetchone():
                raise ValueError("fep_prior_day_required")
        # Monday starts after its already archived Hungarian trial; all later days start at zero.
        cursor = 1 if day == 1 else 0
    db.execute("INSERT OR IGNORE INTO jobs(id,recipe,version,mode,status,cursor) VALUES(?,?,?,?,?,?)",
        (str(uuid.uuid4()), p["recipe_id"], ex.VERSION, mode, "queued", cursor))
    job = db.execute("SELECT id,status FROM jobs WHERE recipe=? AND version=? AND mode=?", (p["recipe_id"], ex.VERSION, mode)).fetchone()
    db.execute("INSERT OR IGNORE INTO poster_week_v3_gates VALUES(?,?,?)", (job["id"], p["preflight_event_id"], canonical(approval).decode()))
    return dict(job)


def before_render(state, job, config):
    ex.validate(job["manifest"])
    if job["mode"] != "trial":
        raise ValueError("fep_v3_trial_only")
    with state.transaction() as db:
        row = db.execute("SELECT * FROM poster_week_v3_gates WHERE job_id=?", (job["id"],)).fetchone()
        if not row:
            raise ValueError("fep_preflight_ack_required")
        gate(state, db, row["event_id"], config["renderers"][ex.RENDERER]["image"])
        if job["mode"] == "series":
            approval_check(state, db, job["manifest"], json.loads(row["approval"]))
    from storage import safe_path
    from free_exam_posters_v3_preflight import input_check
    root = safe_path(config["recipe_root"], job["manifest"]["recipe_id"] + "/" + ex.VERSION)
    if not input_check(root, job["manifest"], job["manifest"]["videos"][job["cursor"]])["ok"]:
        raise ValueError("fep_render_input_check_failed")
