"""Durable ACK and archived-trial gates for the 26-language school situations; old contracts untouched."""
import json
import time
import uuid

import school_situations_i18n as ex
from contract import canonical, digest


def tables(db):
    db.execute("CREATE TABLE IF NOT EXISTS school_i18n_checks(event_id TEXT PRIMARY KEY,report TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS school_i18n_gates(job_id TEXT PRIMARY KEY,event_id TEXT NOT NULL,approval TEXT)")


def record(state, report):
    with state.transaction() as db:
        before = db.execute("SELECT COALESCE(MAX(rowid),0) FROM outbox").fetchone()[0]
        state.emit(db, "self_check", ex.CONTRACT_ID, report)
        row = db.execute("SELECT id FROM outbox WHERE rowid>? ORDER BY rowid DESC LIMIT 1", (before,)).fetchone()
        db.execute("INSERT INTO school_i18n_checks VALUES(?,?)", (row["id"], canonical(report).decode()))
        return row["id"]


def gate(state, db, event_id, image=None):
    row = db.execute("SELECT c.report,o.sent FROM school_i18n_checks c JOIN outbox o ON o.id=c.event_id WHERE c.event_id=?", (event_id,)).fetchone()
    if not row or row["sent"] != 1:
        raise ValueError("sci_preflight_ack_required")
    r = json.loads(row["report"])
    if r.get("ok") is not True or r.get("contract_sha256") != digest(ex.contract_export()) or len(r.get("recipe_hashes", {})) != 4 or (image is not None and r.get("image") != image):
        raise ValueError("sci_preflight_failed")
    for topic in ex.TOPICS:
        rec = db.execute("SELECT hash FROM recipes WHERE id=? AND version=?", (ex.recipe_id(topic), ex.VERSION)).fetchone()
        if not rec or rec["hash"] != r["recipe_hashes"].get(ex.recipe_id(topic)) or rec["hash"] != digest(ex.template(topic)):
            raise ValueError("sci_preflight_stale")
    return r


def trial_receipt(state, db):
    row = db.execute("SELECT trial_receipt FROM jobs WHERE recipe=? AND version=? AND mode='trial' AND status='completed'", (ex.TRIAL["recipe_id"], ex.VERSION)).fetchone()
    if not row or not row["trial_receipt"]:
        raise ValueError("sci_verified_en_trial_required")
    r = json.loads(row["trial_receipt"])
    if r.get("object_key") != "%s/%s/%s" % (ex.TRIAL["recipe_id"], ex.VERSION, ex.TRIAL["video_id"]) or state.archive is None or not state.archive.verify(r):
        raise ValueError("sci_trial_archive_unverified")
    return r


def approval_check(state, db, manifest, approval):
    if (approval is None or approval.get("owner_authorized") is not True or approval.get("recipe_sha256") != digest(manifest)
            or approval.get("trial_receipt_sha256") != digest(trial_receipt(state, db))):
        raise ValueError("sci_owner_trial_approval_required")
    if type(approval["approved_at"]) is not int or not 0 < approval["approved_at"] <= int(time.time()) + 60:
        raise ValueError("sci_approval_time")


def start(state, db, p, mode):
    row = db.execute("SELECT manifest FROM recipes WHERE id=? AND version=?", (p["recipe_id"], p["version"])).fetchone()
    if not row:
        raise ValueError("recipe_not_registered")
    manifest = ex.validate(json.loads(row["manifest"]))
    gate(state, db, p["preflight_event_id"])
    approval, cursor = p.get("approval"), 0
    if mode == "series":
        approval_check(state, db, manifest, approval)
        i = ex.TOPICS.index(manifest["videos"][0]["topic"])
        for previous in ex.TOPICS[:i]:
            if not db.execute("SELECT 1 FROM jobs WHERE recipe=? AND version=? AND mode='series' AND status='completed'", (ex.recipe_id(previous), ex.VERSION)).fetchone():
                raise ValueError("sci_prior_topic_required")
    else:
        if (p["recipe_id"], p.get("video_id")) != (ex.TRIAL["recipe_id"], ex.TRIAL["video_id"]):
            raise ValueError("sci_single_en_trial_only")
        # The trial renders exactly this one video of the 26-language recipe.
        cursor = [v["video_id"] for v in manifest["videos"]].index(ex.TRIAL["video_id"])
    db.execute("INSERT OR IGNORE INTO jobs(id,recipe,version,mode,status,cursor) VALUES(?,?,?,?,?,?)", (str(uuid.uuid4()), p["recipe_id"], ex.VERSION, mode, "queued", cursor))
    job = db.execute("SELECT id,status FROM jobs WHERE recipe=? AND version=? AND mode=?", (p["recipe_id"], ex.VERSION, mode)).fetchone()
    db.execute("INSERT OR IGNORE INTO school_i18n_gates VALUES(?,?,?)", (job["id"], p["preflight_event_id"], canonical(approval).decode()))
    return dict(job)


def before_render(state, job, config):
    ex.validate(job["manifest"])
    with state.transaction() as db:
        row = db.execute("SELECT * FROM school_i18n_gates WHERE job_id=?", (job["id"],)).fetchone()
        if not row:
            raise ValueError("sci_preflight_ack_required")
        gate(state, db, row["event_id"], config["renderers"][ex.RENDERER]["image"])
        if job["mode"] == "series":
            approval_check(state, db, job["manifest"], json.loads(row["approval"]))
    from storage import safe_path
    from school_situations_i18n_preflight import input_check
    root = safe_path(config["recipe_root"], job["manifest"]["recipe_id"] + "/" + ex.VERSION)
    if not input_check(root, job["manifest"], job["manifest"]["videos"][job["cursor"]])["ok"]:
        raise ValueError("sci_render_input_check_failed")
