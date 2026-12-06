import json
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import free_exam_posters as ex
import free_exam_posters_media as media
import free_exam_posters_state as gates
from contract import MAX_MANIFEST_BYTES, canonical, digest
from recipe_runtime import validate_command, validate_recipe
from state import State


def command(op, payload):
    return {"schema_version":1, "delivery_id":str(uuid.uuid4()), "operation":op, "payload":payload}


class ContractTests(unittest.TestCase):
    def test_exact_seven_recipes_cover_189_videos_and_27_languages(self):
        self.assertEqual(len(ex.RECIPES), 7)
        self.assertEqual(len(ex.LANGUAGES), 27)
        self.assertEqual(sum(len(r["videos"]) for r in ex.RECIPES.values()), 189)
        for day in ex.DAYS:
            recipe = ex.template(day)
            self.assertIs(validate_recipe(recipe), recipe)
            self.assertEqual(len(recipe["videos"]), 27)
            self.assertLessEqual(len(canonical(recipe)), MAX_MANIFEST_BYTES)

    def test_changed_recipe_is_rejected(self):
        recipe = ex.template(1); recipe["videos"][0]["duration_ms"] += 1
        with self.assertRaises(ValueError): validate_recipe(recipe)

    def test_every_opening_feedback_and_outro_meets_the_requested_limits(self):
        for recipe in ex.RECIPES.values():
            for video in recipe["videos"]:
                self.assertLessEqual(video["opening_exam_name_end_seconds"], 3.0)
                self.assertIn(video["opening_display_name"], video["scenes"][0]["display"])
                self.assertGreaterEqual(video["scenes"][2]["frames"], 150)
                self.assertGreaterEqual(video["scenes"][-1]["frames"], 96)
                self.assertEqual(video["scenes"][-2]["visual"], "gold-dog-cta")
                self.assertIs(video["official_exam_score"], False)
                self.assertIs(video["overlay_human_reviewed"], False)
                self.assertEqual(ex.video_errors(video), [])

    def test_sunday_ielts_is_a_distinct_six_scene_variant(self):
        monday = ex.template(1)["videos"][0]; sunday = ex.template(7)["videos"][0]
        self.assertEqual(monday["language"], "hu"); self.assertEqual(sunday["language"], "hu")
        self.assertEqual(len(monday["scenes"]), 5); self.assertEqual(len(sunday["scenes"]), 6)
        self.assertEqual(sunday["scenes"][3]["line"], "situation-05")

    def test_only_one_hungarian_ielts_trial_is_accepted(self):
        p = {"recipe_id":ex.TRIAL["recipe_id"], "version":"v1", "video_id":ex.TRIAL["video_id"], "preflight_event_id":str(uuid.uuid4())}
        validate_command(command("trial", p))
        for change in ({"video_id":"free-exam-posters-20261207-v1-01-en"}, {"recipe_id":ex.recipe_id(2)}, {"version":"v2"}):
            with self.assertRaises(ValueError): validate_command(command("trial", dict(p, **change)))
        with self.assertRaises(ValueError): validate_command(command("trial", {k:v for k,v in p.items() if k != "preflight_event_id"}))


class GateTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.state = State(Path(self.dir.name) / "state.db")
        for day in ex.DAYS: self.state.apply(command("register_recipe", ex.template(day)))

    def tearDown(self): self.dir.cleanup()

    def ack(self):
        report = {"ok":True, "contract_sha256":digest(ex.contract_export()), "image":None,
            "recipe_hashes":{ex.recipe_id(day):digest(ex.template(day)) for day in ex.DAYS}}
        event = gates.record(self.state, report)
        with self.state.transaction() as db: db.execute("UPDATE outbox SET sent=1 WHERE id=?", (event,))
        return event

    def test_trial_needs_acked_aggregate_preflight(self):
        p = dict(ex.TRIAL, preflight_event_id=str(uuid.uuid4()))
        with self.assertRaises(ValueError): self.state.apply(command("trial", p))

    def test_trial_is_exactly_the_hungarian_video(self):
        event = self.ack()
        job = self.state.apply(command("trial", dict(ex.TRIAL, preflight_event_id=event)))
        with self.state.transaction() as db: cursor = db.execute("SELECT cursor FROM jobs WHERE id=?", (job["id"],)).fetchone()[0]
        self.assertEqual(ex.template(1)["videos"][cursor]["video_id"], ex.TRIAL["video_id"])

    def test_monday_series_reuses_the_archived_trial(self):
        event = self.ack(); recipe = ex.template(1)
        fake = {"object_key":ex.TRIAL["recipe_id"]+"/v1/"+ex.TRIAL["video_id"]}
        approval = {"approval_id":str(uuid.uuid4()), "recipe_sha256":digest(recipe), "trial_receipt_sha256":digest(fake),
            "approved_at":1, "owner_authorized":True}
        with patch.object(gates, "trial_receipt", return_value=fake), patch.object(gates.time, "time", return_value=2):
            job = self.state.apply(command("start_series", {"recipe_id":ex.recipe_id(1), "version":"v1", "preflight_event_id":event, "approval":approval}))
        with self.state.transaction() as db: cursor = db.execute("SELECT cursor FROM jobs WHERE id=?", (job["id"],)).fetchone()[0]
        self.assertEqual(cursor, 1)

    def test_later_day_requires_prior_completed_day(self):
        event = self.ack(); recipe = ex.template(2)
        approval = {"approval_id":str(uuid.uuid4()), "recipe_sha256":digest(recipe), "trial_receipt_sha256":"a"*64,
            "approved_at":1, "owner_authorized":True}
        with patch.object(gates, "trial_receipt", return_value={"object_key":"k"}), patch.object(gates.time, "time", return_value=2):
            with self.assertRaises(ValueError): self.state.apply(command("start_series", {"recipe_id":ex.recipe_id(2), "version":"v1", "preflight_event_id":event, "approval":approval}))


class FrameTests(unittest.TestCase):
    video = ex.template(1)["videos"][0]

    def rec(self, text, role="body", top=500):
        return {"kind":"text", "role":role, "text":text, "left":100, "right":900, "top":top, "bottom":top+60}

    def test_feedback_requires_the_two_exact_overlay_lines(self):
        v = self.video; s = v["scenes"][2]; frame = s["start_frame"]
        records = [self.rec(s["display"]), self.rec(s["overlay"][0], "overlay", 1040), self.rec(s["overlay"][1], "overlay", 1160)]
        self.assertEqual(media.check_frame({"records":records}, frame, v), [])
        self.assertIn("fep_feedback_overlay", media.check_frame({"records":records[:1]}, frame, v))

    def test_gold_and_black_outros_do_not_allow_percentage_overlay(self):
        v = self.video; gold = v["scenes"][-2]; black = v["scenes"][-1]
        dog = {"kind":"image", "role":"dog", "text":"", "left":400, "right":600, "top":300, "bottom":450}
        g = [self.rec(gold["display"], top=900), dog]
        self.assertEqual(media.check_frame({"records":g}, gold["start_frame"], v), [])
        g.append(self.rec("Not an official exam score", "overlay", 1100))
        self.assertIn("fep_gold_outro_content", media.check_frame({"records":g}, gold["start_frame"], v))
        self.assertEqual(media.check_frame({"records":[self.rec("kylo.study", top=900), dog]}, black["start_frame"], v), [])


if __name__ == "__main__": unittest.main()


class JsSenderRegistrationTests(unittest.TestCase):
    def test_js_whole_number_floats_register_as_exact_contract_copy(self):
        import copy, uuid, recipe_runtime
        import free_exam_posters as fep
        for exact in fep.CONTRACT["recipes"]:
            sent = json.loads(json.dumps(exact).replace(".0,", ",").replace(".0}", "}"))
            cmd = {"schema_version": 1, "delivery_id": str(uuid.uuid4()), "operation": "register_recipe", "payload": sent}
            recipe_runtime.validate_command(cmd)
            self.assertEqual(json.dumps(cmd["payload"], sort_keys=True), json.dumps(exact, sort_keys=True))

    def test_changed_value_still_rejected(self):
        import copy, uuid, recipe_runtime
        import free_exam_posters as fep
        bad = copy.deepcopy(fep.CONTRACT["recipes"][0])
        bad["videos"][0]["scenes"][0]["audio_duration_seconds"] += 0.5
        with self.assertRaises(ValueError):
            recipe_runtime.validate_command({"schema_version": 1, "delivery_id": str(uuid.uuid4()), "operation": "register_recipe", "payload": bad})
