import copy, hashlib, json, unittest
from pathlib import Path
import exam_situations as ex
import exam_situations_media as m
from recipe_runtime import validate_recipe, validate_command

HERE = Path(__file__).parent
UUID = "8a6e2b55-4f4c-4b8e-9e4e-6a5f3d2c1b0a"


def frame_row(exam, frame, texts, scene=0):
    return {"frame": frame, "exam": exam, "scene": scene, "records": [{"kind": "text", "role": r, "text": t, "left": l, "right": rr, "top": tp, "bottom": b} for r, t, l, rr, tp, b in texts]}


class ExamSituations(unittest.TestCase):
    def test_three_exact_trials_validate(self):
        for exam in ex.EXAMS:
            self.assertEqual(ex.diagnose(ex.template(exam)), [])
            self.assertEqual(validate_recipe(ex.template(exam)), ex.template(exam))

    def test_changed_audio_checksum_rejected_with_all_errors(self):
        r = ex.template("goethe-b2")
        r["files"][0]["sha256"] = "0" * 64
        r["videos"][0]["timeline"]["sceneFrames"][0] += 1
        errors = ex.diagnose(r)
        self.assertGreaterEqual(len(errors), 2)
        with self.assertRaises(ValueError):
            validate_recipe(r)

    def test_scene_boundaries_come_from_scene_frames(self):
        for exam in ex.EXAMS:
            t = copy.deepcopy(ex.APPROVED["exams"][exam]["timeline"])
            t["timing"][2]["end_ms"] += 33
            self.assertIn("exsit_frame_timing_mismatch", [e["code"] for e in ex.timeline_errors(exam, t)])

    def test_black_outro_is_two_seconds_after_one_second_hold(self):
        t = copy.deepcopy(ex.APPROVED["exams"]["ielts"]["timeline"])
        t["outro"]["black_start_frame"] -= 20
        self.assertIn("exsit_outro_hold_invalid", [e["code"] for e in ex.timeline_errors("ielts", t)])

    def test_speed_or_trim_policy_rejected(self):
        t = copy.deepcopy(ex.APPROVED["exams"]["toefl"]["timeline"])
        t["audio_policy"]["playback_rate"] = 1.1
        self.assertIn("exsit_audio_policy_invalid", [e["code"] for e in ex.timeline_errors("toefl", t)])

    def test_series_and_other_versions_rejected(self):
        p = {"recipe_id": ex.recipe_id("ielts"), "version": "v1"}
        with self.assertRaisesRegex(ValueError, "trial_only_recipe"):
            validate_command({"schema_version": 1, "delivery_id": UUID, "operation": "start_series", "payload": p})
        with self.assertRaisesRegex(ValueError, "exsit_trial_invalid"):
            validate_command({"schema_version": 1, "delivery_id": UUID, "operation": "trial", "payload": {**p, "version": "v2"}})

    def test_register_command_accepts_exact_recipe(self):
        raw = {"schema_version": 1, "delivery_id": UUID, "operation": "register_recipe", "payload": ex.template("toefl")}
        self.assertIs(validate_command(raw), raw)

    def test_percentage_requires_practice_label(self):
        v = ex.template("toefl")["videos"][0]
        row = frame_row("toefl", 0, [("title", "TOEFL szóbeli", 85, 400, 250, 320), ("task", "78%", 130, 300, 670, 780)])
        self.assertIn("exsit_percentage_without_practice_label", m.check_frame(row, 0, v))
        row["records"].append({"kind": "text", "role": "task", "text": ex.PRACTICE_LABEL, "left": 370, "right": 880, "top": 670, "bottom": 780})
        self.assertNotIn("exsit_percentage_without_practice_label", m.check_frame(row, 0, v))

    def test_forbidden_toefl_and_goethe_claims(self):
        v = ex.template("toefl")["videos"][0]
        row = frame_row("toefl", 0, [("title", "TOEFL szóbeli", 85, 400, 250, 320), ("task", "Érthetőség", 130, 300, 670, 780)])
        self.assertIn("exsit_unverified_claim", m.check_frame(row, 0, v))
        g = ex.template("goethe-b2")["videos"][0]
        row = frame_row("goethe-b2", 0, [("title", "Goethe B2", 85, 400, 250, 320), ("task", "Javítókulcs", 130, 300, 670, 780)])
        self.assertIn("exsit_unverified_claim", m.check_frame(row, 0, g))

    def test_caption_outside_its_region_and_title_missing(self):
        v = ex.template("ielts")["videos"][0]
        sub = v["timeline"]["subtitles"][0]["text"]
        row = frame_row("ielts", 0, [("caption", sub, 105, 900, 1000, 1100)])
        codes = m.check_frame(row, 0, v)
        self.assertIn("exsit_region_violation", codes)
        self.assertIn("exsit_exam_title_missing", codes)

    def test_outro_texts_required_on_black(self):
        v = ex.template("ielts")["videos"][0]
        f = v["timeline"]["outro"]["black_start_frame"] + 1
        self.assertIn("exsit_outro_missing", m.check_frame(frame_row("ielts", f, [("task", "kylo.study", 110, 900, 820, 930)], 6), f, v))

    def test_truncated_audio_rejected(self):
        with self.assertRaisesRegex(ValueError, "exsit_audio_truncated"):
            m.waveform_metrics([1, 2, 3], [1, 2])

    def test_renderer_copies_and_sums(self):
        for name in ("exam_situations.py", "exam_situations_media.py", "exam-situations-approved.json"):
            self.assertEqual((HERE / name).read_bytes(), (HERE / "exam-situations-renderer/validation" / name).read_bytes())
        for line in (HERE / "exam-situations-renderer/SHA256SUMS").read_text().splitlines():
            digest, name = line.split("  ", 1)
            self.assertEqual(hashlib.sha256((HERE / "exam-situations-renderer" / name).read_bytes()).hexdigest(), digest, name)

    def test_activation_grants_only_three_scenes_and_installs_files(self):
        act = (HERE / "activate-manager.sh").read_text()
        self.assertIn('ALLOWED_EXTRA["exam-situations-hu-v1"] = ["exam-situation-%s-hu-v1" % e for e in ("ielts", "goethe-b2", "toefl")]', act)
        for script in ("install.sh", "activate-manager.sh"):
            for name in ("exam_situations.py", "exam_situations_media.py", "exam_situations_preflight.py", "exam-situations-approved.json"):
                self.assertIn(name, (HERE / script).read_text())

    def test_legacy_routes_untouched(self):
        import seven_stories
        self.assertEqual(seven_stories.diagnose(seven_stories.template("hajo")), [])
        self.assertFalse(ex.targeted(seven_stories.template("hajo")))


if __name__ == "__main__":
    unittest.main()
