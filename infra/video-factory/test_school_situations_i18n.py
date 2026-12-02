import copy
import json
import tempfile
import unittest
import uuid
from pathlib import Path

import school_situations_i18n as ex
import school_situations_i18n_media as media
import school_situations_i18n_state as gates
from recipe_runtime import validate_recipe, validate_command
from state import State

HERE = Path(__file__).parent


def command(op, p):
    return {"schema_version": 1, "delivery_id": str(uuid.uuid4()), "operation": op, "payload": p}


class Contract(unittest.TestCase):
    def test_pinned_contract_recipes_validate_and_route_before_hu(self):
        self.assertEqual(len(ex.LANGUAGES), 26); self.assertNotIn("hu", ex.LANGUAGES)
        for t in ex.TOPICS:
            self.assertEqual(validate_recipe(ex.template(t)), ex.template(t))
            self.assertEqual(len(ex.template(t)["videos"]), 26)

    def test_changed_recipe_is_rejected(self):
        r = ex.template("tortes-egyenlet"); r["videos"][0]["duration_ms"] += 1
        with self.assertRaises(ValueError):
            validate_recipe(r)

    def test_every_crop_reaches_44px_and_shows_no_percentage(self):
        for t in ex.TOPICS:
            for lang in ex.LANGUAGES:
                self.assertEqual(ex.screen_errors(t, lang), [], (t, lang))
                for s in ex.screens(t, lang):
                    self.assertGreaterEqual(s["source_text_px"] * 845 / s["width"], 44)
                    self.assertIs(s["percent_visible"], False)

    def test_only_the_english_tortes_trial_is_accepted(self):
        p = {"recipe_id": "school-situation-tortes-egyenlet-i18n", "version": "v1", "video_id": "tortes-egyenlet-en", "preflight_event_id": str(uuid.uuid4())}
        validate_command(command("trial", p))
        for change in ({"video_id": "tortes-egyenlet-de"}, {"recipe_id": "school-situation-trigonometria-i18n", "video_id": "trigonometria-en"}):
            with self.assertRaises(ValueError):
                validate_command(command("trial", dict(p, **change)))
        with self.assertRaises(ValueError):
            validate_command(command("trial", {k: v for k, v in p.items() if k != "preflight_event_id"}))


class Gates(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.state = State(Path(self.dir.name) / "s.db")

    def tearDown(self):
        self.dir.cleanup()

    def register(self):
        for t in ex.TOPICS:
            self.state.apply(command("register_recipe", ex.template(t)))

    def test_trial_needs_acked_preflight(self):
        self.register()
        p = {"recipe_id": ex.TRIAL["recipe_id"], "version": "v1", "video_id": ex.TRIAL["video_id"], "preflight_event_id": str(uuid.uuid4())}
        with self.assertRaises(ValueError):
            self.state.apply(command("trial", p))

    def test_trial_renders_exactly_the_english_video_once(self):
        self.register()
        from contract import digest
        report = {"ok": True, "contract_sha256": digest(ex.contract_export()), "recipe_hashes": {ex.recipe_id(t): digest(ex.template(t)) for t in ex.TOPICS}, "image": None}
        event = gates.record(self.state, report)
        with self.state.transaction() as db:
            db.execute("UPDATE outbox SET sent=1 WHERE id=?", (event,))
        job = self.state.apply(command("trial", {"recipe_id": ex.TRIAL["recipe_id"], "version": "v1", "video_id": ex.TRIAL["video_id"], "preflight_event_id": event}))
        with self.state.transaction() as db:
            row = db.execute("SELECT cursor FROM jobs WHERE id=?", (job["id"],)).fetchone()
        manifest = ex.template("tortes-egyenlet")
        self.assertEqual(manifest["videos"][row["cursor"]]["video_id"], "tortes-egyenlet-en")
        with self.state.transaction() as db:
            db.execute("UPDATE jobs SET status='rendering',lease='L',expires=9999999999 WHERE id=?", (job["id"],))
        self.state.finish_video({"id": job["id"], "lease": "L", "manifest": manifest, "cursor": row["cursor"]}, "k", {"object_key": "k"})
        with self.state.transaction() as db:
            self.assertEqual(db.execute("SELECT status FROM jobs WHERE id=?", (job["id"],)).fetchone()["status"], "completed")

    def test_series_requires_owner_approval_of_archived_trial(self):
        self.register()
        with self.state.transaction() as db, self.assertRaises(ValueError):
            gates.approval_check(self.state, db, ex.template("tortes-egyenlet"), None)


class Frames(unittest.TestCase):
    video = ex.template("tortes-egyenlet")["videos"][5]
    t = {"outro": {"gold_start_frame": 715, "black_start_frame": 1011}, "texts": {"cta": "Try it free for 14 days!", "topic_question": "Q?", "domain": "kylo.study"},
         "subtitles": [{"start_ms": 23900, "end_ms": 25000, "text": "Try Kylo", "scene": 3}]}

    def rec(self, text, role="task", top=850):
        return {"kind": "text", "role": role, "text": text, "left": 110, "right": 900, "top": top, "bottom": top + 60}

    def test_gold_outro_allows_only_cta_and_question(self):
        ok = {"records": [self.rec("Try it free for 14 days!"), self.rec("Q?", top=1000)]}
        self.assertEqual(media.check_frame(ok, 720, self.video, self.t, ["a", "b"]), [])
        bad = {"records": ok["records"] + [self.rec("Try Kylo", "caption", 1200)]}
        self.assertTrue(media.check_frame(bad, 720, self.video, self.t, ["a", "b"]))

    def test_black_outro_only_domain(self):
        self.assertEqual(media.check_frame({"records": [self.rec("kylo.study")]}, 1020, self.video, self.t, ["a", "b"]), [])
        self.assertIn("sci_outro_missing", media.check_frame({"records": [self.rec("kylo.study"), self.rec("A te AI magántanárod", top=950)]}, 1020, self.video, self.t, ["a", "b"]))


if __name__ == "__main__":
    unittest.main()
