"""Durable single-video scheduling with an outbox. SQLite is host-local only."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import time
import uuid
from contract import BATCH_SIZE, MAX_ATTEMPTS, canonical, digest
from recipe_runtime import validate_command


class State:
    def __init__(self, path, archive=None):
        self.path = str(path)
        self.archive = archive
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS recipes(id TEXT, version TEXT, hash TEXT, manifest TEXT, PRIMARY KEY(id,version));
            CREATE TABLE IF NOT EXISTS commands(id TEXT PRIMARY KEY, hash TEXT, result TEXT);
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, recipe TEXT, version TEXT, mode TEXT, status TEXT, attempts INTEGER DEFAULT 0, cursor INTEGER DEFAULT 0, lease TEXT, expires INTEGER, trial_receipt TEXT, UNIQUE(recipe,version,mode));
            CREATE TABLE IF NOT EXISTS outputs(video_id TEXT PRIMARY KEY, receipt TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY, body TEXT NOT NULL, sent INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, at INTEGER, kind TEXT, entity TEXT);
            """)
            from universal_state import tables
            tables(db)
            from seven_series_state import tables as series_tables
            series_tables(db)
            from exam_situations_i18n_state import tables as exam_i18n_tables
            exam_i18n_tables(db)
            from school_situations_i18n_state import tables as school_i18n_tables
            school_i18n_tables(db)
            from free_exam_posters_state import tables as poster_week_tables
            poster_week_tables(db)
            from free_exam_posters_v2_state import tables as poster_week_v2_tables
            poster_week_v2_tables(db)
            from free_exam_posters_v3_state import tables as poster_week_v3_tables
            poster_week_v3_tables(db)
            from free_exam_posters_v4_state import tables as poster_week_v4_tables
            poster_week_v4_tables(db)
            from poster_topics_state import tables as poster_topics_tables
            poster_topics_tables(db)
            from poster_additions_state import tables as additions_tables
            additions_tables(db)
            from monitoring import tables as monitor_tables
            monitor_tables(db)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def emit(self, db, kind, entity, result):
        db.execute("INSERT INTO events(at,kind,entity) VALUES(?,?,?)", (int(time.time()), kind, entity))
        body = {"schema_version": 1, "event_id": str(uuid.uuid4()), "kind": kind, "entity_id": entity, "result": result}
        db.execute("INSERT INTO outbox(id,body) VALUES(?,?)", (body["event_id"], canonical(body).decode()))

    def apply(self, command):
        validate_command(command)
        cid, op, p = command["delivery_id"], command["operation"], command["payload"]
        identity = digest(command)
        with self.transaction() as db:
            previous = db.execute("SELECT * FROM commands WHERE id=?", (cid,)).fetchone()
            if previous:
                if previous["hash"] != identity:
                    raise ValueError("delivery_identity_conflict")
                return json.loads(previous["result"])
            if command["schema_version"] == 2:
                from universal_state import apply
                result = apply(self, db, command)
            elif op == "register_recipe":
                row = db.execute("SELECT hash FROM recipes WHERE id=? AND version=?", (p["recipe_id"], p["version"])).fetchone()
                if row and row["hash"] != digest(p):
                    raise ValueError("immutable_recipe_conflict")
                db.execute("INSERT OR IGNORE INTO recipes VALUES(?,?,?,?)", (p["recipe_id"], p["version"], digest(p), canonical(p).decode()))
                result = {"status": "registered", "recipe_sha256": digest(p)}
            elif op == "self_check":
                result = {"status": "self_check_requested", "contract_id": p["contract_id"]}
            elif op in {'trial','start_series'} and __import__('poster_additions').targeted(p):
                from poster_additions_state import start as additions_start
                result = additions_start(self, db, p, 'trial' if op == 'trial' else 'series')
            elif op in {'trial','start_series'} and __import__('poster_topics').targeted(p):
                from poster_topics_state import start as poster_topics_start
                result = poster_topics_start(self, db, p, 'trial' if op == 'trial' else 'series')
            elif op in {'trial','start_series'} and __import__('free_exam_posters_v4').targeted(p):
                from free_exam_posters_v4_state import start as poster_week_v4_start
                result = poster_week_v4_start(self, db, p, 'trial' if op == 'trial' else 'series')
            elif op in {'trial','start_series'} and __import__('free_exam_posters_v3').targeted(p):
                from free_exam_posters_v3_state import start as poster_week_v3_start
                result = poster_week_v3_start(self, db, p, 'trial' if op == 'trial' else 'series')
            elif op in {'trial','start_series'} and __import__('free_exam_posters_v2').targeted(p):
                from free_exam_posters_v2_state import start as poster_week_v2_start
                result = poster_week_v2_start(self, db, p, 'trial' if op == 'trial' else 'series')
            elif op in {'trial','start_series'} and __import__('free_exam_posters').targeted(p):
                from free_exam_posters_state import start as poster_week_start
                result = poster_week_start(self, db, p, 'trial' if op == 'trial' else 'series')
            elif op in {'trial','start_series'} and __import__('school_situations_i18n').targeted(p):
                from school_situations_i18n_state import start as school_i18n_start
                result = school_i18n_start(self, db, p, 'trial' if op == 'trial' else 'series')
            elif op in {'trial','start_series'} and __import__('exam_situations_i18n').targeted(p):
                from exam_situations_i18n_state import start
                result = start(self, db, p, 'trial' if op == 'trial' else 'series')
            elif op == "start_series" and __import__('seven_series').targeted(p):
                from seven_series_state import start
                result = start(self, db, p)
            elif op in {"trial", "start_series"}:
                recipe = db.execute("SELECT * FROM recipes WHERE id=? AND version=?", (p["recipe_id"], p["version"])).fetchone()
                if not recipe:
                    raise ValueError("recipe_not_registered")
                manifest = json.loads(recipe["manifest"])
                mode = "trial" if op == "trial" else "series"
                if mode == "trial" and manifest.get("renderer") == "school-situations-hu-v2":
                    import school_situations_v2
                    first = school_situations_v2.recipe_id(school_situations_v2.FIRST_TRIAL)
                    if p["recipe_id"] != first and not db.execute("SELECT 1 FROM jobs WHERE recipe=? AND version='v2' AND mode='trial' AND status='completed'", (first,)).fetchone():
                        raise ValueError("school_first_trial_required")
                if mode == "trial" and manifest.get("renderer") == "school-situations-hu-v1":
                    import school_situations
                    first = school_situations.recipe_id(school_situations.FIRST_TRIAL)
                    if p["recipe_id"] != first and not db.execute("SELECT 1 FROM jobs WHERE recipe=? AND version='v1' AND mode='trial' AND status='completed'", (first,)).fetchone():
                        raise ValueError("school_first_trial_required")
                if mode == "series":
                    if manifest["recipe_id"] in {"ielts-cs-trial", "malacpersely-hu-trial", "malacpersely-i18n-en-trial"} or manifest.get("renderer") in {"piggy-bank-safe-v1", "exam-simulator-safe-v1", "seven-stories-hu-v1", "exam-situations-hu-v1", "school-situations-hu-v1", "school-situations-hu-v2"}:
                        raise ValueError("trial_only_recipe")
                    continuation = manifest.get("continuation")
                    source_id = continuation["trial_recipe_id"] if continuation else p["recipe_id"]
                    source_version = continuation["trial_version"] if continuation else p["version"]
                    source = db.execute("SELECT manifest FROM recipes WHERE id=? AND version=?", (source_id, source_version)).fetchone()
                    if continuation:
                        if self.archive is None or not all(self.archive.verify(item["receipt"]) for item in continuation["completed"]):
                            raise ValueError("completed_archive_unverified")
                        source_manifest = json.loads(source["manifest"]) if source else {}
                        if source_manifest.get("renderer") != manifest["renderer"] or source_manifest.get("series") != manifest["series"] or {v["scene"] for v in source_manifest.get("videos", [])} != {v["scene"] for v in manifest["videos"]}:
                            raise ValueError("continuation_renderer_mismatch")
                    trial = db.execute("SELECT * FROM jobs WHERE recipe=? AND version=? AND mode='trial' AND status='completed'", (source_id, source_version)).fetchone()
                    approval = p["approval"]
                    if not trial or recipe["hash"] != approval["recipe_sha256"] or digest(json.loads(trial["trial_receipt"])) != approval["trial_receipt_sha256"]:
                        raise ValueError("verified_trial_approval_required")
                    if continuation and not any(digest(item["receipt"]) == approval["trial_receipt_sha256"] for item in continuation["completed"]):
                        raise ValueError("trial_receipt_not_preserved")
                    if not 0 < approval["approved_at"] <= int(time.time()) + 60:
                        raise ValueError("invalid_approval_time")
                    if manifest["series"] not in {"professional", "ielts"}:
                        # All prior IELTS series must be complete, and one must exist.
                        rows = db.execute("SELECT j.status,r.manifest FROM jobs j JOIN recipes r ON r.id=j.recipe AND r.version=j.version WHERE j.mode='series'").fetchall()
                        ielts = [r for r in rows if json.loads(r["manifest"])["series"] == "ielts"]
                        if not ielts or any(r["status"] != "completed" for r in ielts):
                            raise ValueError("ielts_first_required")
                jid = str(uuid.uuid4())
                db.execute("INSERT OR IGNORE INTO jobs(id,recipe,version,mode,status) VALUES(?,?,?,?,?)", (jid, p["recipe_id"], p["version"], mode, "queued"))
                row = db.execute("SELECT id,status FROM jobs WHERE recipe=? AND version=? AND mode=?", (p["recipe_id"], p["version"], mode)).fetchone()
                result = dict(row)
            elif op == "preview":
                output = db.execute("SELECT receipt FROM outputs WHERE video_id=?", (p["video_id"],)).fetchone()
                result = {"status": "available" if output else "missing", "video_id": p["video_id"], "requires_authenticated_stream": True}
            else:
                job = db.execute("SELECT * FROM jobs WHERE id=?", (p["job_id"],)).fetchone()
                if not job:
                    raise ValueError("job_not_found")
                if op == "pause" and job["status"] != "completed":
                    # Running video finishes first; its completion preserves pause.
                    db.execute("UPDATE jobs SET status='paused' WHERE id=?", (job["id"],))
                elif op == "resume" and job["status"] == "paused":
                    db.execute("UPDATE jobs SET status=CASE WHEN lease IS NULL THEN 'queued' ELSE 'rendering' END WHERE id=?", (job["id"],))
                elif op == "retry":
                    if job["status"] not in {"failed", "blocked"} or job["attempts"] >= MAX_ATTEMPTS:
                        raise ValueError("retry_not_allowed")
                    db.execute("UPDATE jobs SET status='queued' WHERE id=?", (job["id"],))
                result = dict(db.execute("SELECT id,status,cursor,attempts FROM jobs WHERE id=?", (job["id"],)).fetchone())
            db.execute("INSERT INTO commands VALUES(?,?,?)", (cid, identity, canonical(result).decode()))
            self.emit(db, "command_result", cid, result)
            return result

    def reject(self, command, code, detail=None):
        """Persist a bounded failure for a delivered command, without storing its payload."""
        cid = command.get("delivery_id") if isinstance(command, dict) else None
        try:
            if str(uuid.UUID(cid)) != cid:
                return
        except (ValueError, TypeError, AttributeError):
            return
        identity = digest(command)
        with self.transaction() as db:
            previous = db.execute("SELECT hash FROM commands WHERE id=?", (cid,)).fetchone()
            if previous:
                return
            result = {"ok": False, "error": code, **({"detail": detail} if detail else {})}
            db.execute("INSERT INTO commands VALUES(?,?,?)", (cid, identity, canonical(result).decode()))
            self.emit(db, "command_result", cid, result)

    def claim(self, now=None):
        now = int(time.time()) if now is None else now
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM universal_jobs WHERE lease IS NOT NULL AND expires>=?", (now,)).fetchone():
                return None
            expired = db.execute("SELECT * FROM jobs WHERE lease IS NOT NULL AND expires<?", (now,)).fetchall()
            for stale in expired:
                attempts = stale["attempts"] + 1
                status = "failed" if attempts >= MAX_ATTEMPTS else ("paused" if stale["status"] == "paused" else "queued")
                db.execute("UPDATE jobs SET status=?,attempts=?,lease=NULL,expires=NULL WHERE id=?", (status, attempts, stale["id"]))
                self.emit(db, "final_error" if status == "failed" else "lease_recovered", stale["id"], {"code": "lease_expired", "attempts": attempts})
            if db.execute("SELECT 1 FROM jobs WHERE lease IS NOT NULL").fetchone():
                return None
            row = db.execute("SELECT j.*,r.manifest,r.hash FROM jobs j JOIN recipes r ON r.id=j.recipe AND r.version=j.version WHERE j.status='queued' AND (json_extract(r.manifest,'$.renderer') != 'seven-stories-i18n-safe-v1' OR NOT EXISTS (SELECT 1 FROM jobs s JOIN recipes sr ON sr.id=s.recipe AND sr.version=s.version WHERE json_extract(sr.manifest,'$.renderer')='seven-stories-i18n-safe-v1' AND s.status IN ('failed','blocked','paused'))) AND (json_extract(r.manifest,'$.renderer') != 'exam-situations-i18n-v1' OR NOT EXISTS (SELECT 1 FROM jobs s JOIN recipes sr ON sr.id=s.recipe AND sr.version=s.version WHERE json_extract(sr.manifest,'$.renderer')='exam-situations-i18n-v1' AND s.status IN ('failed','blocked','paused'))) AND (json_extract(r.manifest,'$.renderer') != 'free-exam-posters-v1' OR NOT EXISTS (SELECT 1 FROM jobs s JOIN recipes sr ON sr.id=s.recipe AND sr.version=s.version WHERE json_extract(sr.manifest,'$.renderer')='free-exam-posters-v1' AND s.status IN ('failed','blocked','paused'))) ORDER BY j.rowid LIMIT 1").fetchone()
            if not row:
                return None
            lease = str(uuid.uuid4())
            db.execute("UPDATE jobs SET status='rendering',lease=?,expires=? WHERE id=?", (lease, now + 180, row["id"]))
            return {**dict(row), "lease": lease, "manifest": json.loads(row["manifest"])}

    def heartbeat(self, jid, lease):
        with self.transaction() as db:
            now = int(time.time())
            legacy = db.execute("UPDATE jobs SET expires=? WHERE id=? AND lease=? AND expires>=? AND status IN ('rendering','paused')", (now + 180, jid, lease, now)).rowcount == 1
            universal = db.execute("UPDATE universal_jobs SET expires=? WHERE id=? AND lease=? AND expires>=? AND status IN ('running','paused','cancelling')", (now + 180, jid, lease, now)).rowcount == 1
            return legacy or universal

    def output(self, video_id):
        with self.transaction() as db:
            row = db.execute("SELECT receipt FROM outputs WHERE video_id=?", (video_id,)).fetchone()
            return json.loads(row["receipt"]) if row else None

    def monitor_video(self, job, phase, **evidence):
        import seven_series
        if not seven_series.targeted(job.get("manifest")):
            return
        from monitoring import emit, video_result
        with self.transaction() as db:
            row = db.execute("SELECT cursor FROM jobs WHERE id=? AND lease=? AND expires>=? AND status IN ('rendering','paused')",
                             (job["id"], job["lease"], int(time.time()))).fetchone()
            if not row or row["cursor"] != job["cursor"]:
                raise ValueError("lease_lost")
            emit(self, db, "started_verified" if phase == "rendering" else "video_progress", job["id"],
                 {**video_result(job, phase), **evidence})

    def monitor_waiting(self, reason):
        import seven_series
        from monitoring import emit, video_result
        with self.transaction() as db:
            rows = db.execute("SELECT j.*,r.manifest FROM jobs j JOIN recipes r ON r.id=j.recipe AND r.version=j.version WHERE j.status='queued' ORDER BY j.rowid").fetchall()
            for row in rows:
                manifest = json.loads(row["manifest"])
                if seven_series.targeted(manifest):
                    job = {**dict(row), "manifest": manifest}
                    emit(self, db, "scheduler_waiting", job["id"],
                         {**video_result(job, "waiting"), "reason": reason, "status": "queued"})
                    return True
        return False

    def waiting_reason(self):
        # Only classify facts proved by local durable state; never guess the lock owner.
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM jobs WHERE lease IS NOT NULL").fetchone() or db.execute("SELECT 1 FROM universal_jobs WHERE lease IS NOT NULL").fetchone():
                return "active_or_recovering_video"
            rows = db.execute("SELECT j.status,r.manifest FROM jobs j JOIN recipes r ON r.id=j.recipe AND r.version=j.version WHERE j.status IN ('failed','blocked','paused')").fetchall()
            import seven_series
            statuses = {r["status"] for r in rows if seven_series.targeted(json.loads(r["manifest"]))}
            if statuses & {"failed", "blocked"}:
                return "series_failed_or_blocked"
            if "paused" in statuses:
                return "series_paused"
            return "not_eligible"

    def finish_video(self, job, video_id, receipt):
        with self.transaction() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=? AND lease=? AND expires>=? AND status IN ('rendering','paused')", (job["id"], job["lease"], int(time.time()))).fetchone()
            if not row:
                raise ValueError("lease_lost")
            encoded = canonical(receipt).decode()
            prior = db.execute("SELECT receipt FROM outputs WHERE video_id=?", (video_id,)).fetchone()
            if prior and prior["receipt"] != encoded:
                raise ValueError("output_identity_conflict")
            db.execute("INSERT OR IGNORE INTO outputs VALUES(?,?)", (video_id, encoded))
            cursor = row["cursor"] + 1
            total = cursor if row["mode"] == "trial" else len(job["manifest"]["videos"])
            status = "completed" if cursor == total else ("paused" if row["status"] == "paused" else "queued")
            db.execute("UPDATE jobs SET cursor=?,status=?,lease=NULL,expires=NULL,trial_receipt=? WHERE id=?", (cursor, status, encoded if row["mode"] == "trial" else None, job["id"]))
            import seven_series
            if seven_series.targeted(job["manifest"]):
                from monitoring import emit, video_result
                emit(self, db, "video_archived", job["id"],
                     {**video_result(job, "archived"), "completed_cursor": cursor, "status": status,
                      "receipt": receipt, "archive_verified": True})
            if cursor % BATCH_SIZE == 0 or status == "completed":
                self.emit(db, "batch_verified", job["id"], {"cursor": cursor, "status": status, "last_receipt": receipt})

    def fail(self, job, code, blocked=False, failure_report=None):
        with self.transaction() as db:
            changed = db.execute("UPDATE jobs SET status=?,attempts=attempts+1,lease=NULL,expires=NULL WHERE id=? AND lease=?", ("blocked" if blocked else "failed", job["id"], job["lease"])).rowcount
            if changed:
                self.emit(db, "final_error", job["id"], {"code": code, **({"failure_report": failure_report} if failure_report else {})})

    def pending(self):
        with self.transaction() as db:
            return [json.loads(r["body"]) for r in db.execute("SELECT body FROM outbox WHERE sent=0 ORDER BY rowid LIMIT 50")]

    def acknowledge(self, event_id):
        with self.transaction() as db:
            db.execute("UPDATE outbox SET sent=1 WHERE id=?", (event_id,))