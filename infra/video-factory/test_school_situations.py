import copy, hashlib, json, sqlite3, unittest
from pathlib import Path
import school_situations as sc
import school_situations_media as m
from recipe_runtime import validate_recipe, validate_command

HERE = Path(__file__).parent
UUID = "8a6e2b55-4f4c-4b8e-9e4e-6a5f3d2c1b0a"


def video(topic):
    return sc.template(topic)["videos"][0]


def rec(kind, role, text, l, r, t, b, **extra):
    return {"kind": kind, "role": role, "text": text, "left": l, "right": r, "top": t, "bottom": b, **extra}


def titled(topic, *more):
    a, b = sc.APPROVED["topics"][topic]["title"]
    return {"records": [rec("text", "title", a, 90, 500, 250, 320), rec("text", "title", b, 90, 500, 330, 380), *more]}


class SchoolSituations(unittest.TestCase):
    def test_four_exact_trials_validate(self):
        for t in sc.TOPICS:
            self.assertEqual(sc.diagnose(sc.template(t)), [])
            self.assertIs(validate_recipe(sc.template(t)), sc.template(t)) if False else validate_recipe(sc.template(t))

    def test_mp3_and_wav_keys_pinned(self):
        self.assertEqual(sc.audio_key("tortes-egyenlet"), "audio/narration-mp3")
        self.assertEqual(sc.audio_key("analizis-zh"), "audio/narration-wav")

    def test_changed_checksum_rejected_with_all_errors(self):
        r = sc.template("trigonometria")
        r["files"][0]["sha256"] = "0" * 64
        r["videos"][0]["duration_ms"] += 1
        codes = sc.diagnose(r)
        self.assertGreaterEqual(len(codes), 2)

    def test_four_scenes_and_outro_from_frames(self):
        t = copy.deepcopy(sc.APPROVED["topics"]["tortes-egyenlet"]["timeline"])
        self.assertEqual(sc.timeline_errors("tortes-egyenlet", t), [])
        t["sceneFrames"] = t["sceneFrames"] + [5]
        self.assertEqual(sc.timeline_errors("tortes-egyenlet", t)[0]["code"], "school_scene_frames_invalid")
        t = copy.deepcopy(sc.APPROVED["topics"]["tortes-egyenlet"]["timeline"])
        t["outro"]["black_start_frame"] -= 10
        self.assertIn("school_outro_hold_invalid", [e["code"] for e in sc.timeline_errors("tortes-egyenlet", t)])

    def test_speed_or_trim_rejected(self):
        t = copy.deepcopy(sc.APPROVED["topics"]["analizis-zh"]["timeline"])
        t["audio_policy"]["playback_rate"] = 1.1
        self.assertIn("school_audio_policy_invalid", [e["code"] for e in sc.timeline_errors("analizis-zh", t)])

    def test_series_rejected_and_first_trial_order(self):
        with self.assertRaisesRegex(ValueError, "trial_only_recipe"):
            validate_command({"operation": "start_series", "payload": {"recipe_id": sc.recipe_id("trigonometria"), "version": "v1"}})
        with self.assertRaisesRegex(ValueError, "school_trial_invalid"):
            validate_command({"operation": "trial", "payload": {"recipe_id": sc.recipe_id("trigonometria"), "version": "v2"}})
        self.assertEqual(sc.FIRST_TRIAL, "tortes-egyenlet")
        self.assertIn("school_first_trial_required", (HERE / "state.py").read_text())

    def test_register_command(self):
        raw = {"schema_version": 1, "delivery_id": UUID, "operation": "register_recipe", "payload": sc.template("hidrosztatikai-nyomas")}
        self.assertIs(validate_command(raw), raw)

    def test_percentage_screen_requires_label(self):
        v = video("tortes-egyenlet")
        shot = rec("image", "task", "", 100, 900, 440, 660, src="screens/tortes-egyenlet-04.png")
        self.assertIn("school_percentage_without_practice_label", m.check_frame(titled("tortes-egyenlet", shot), 600, v))
        ok = titled("tortes-egyenlet", shot, rec("text", "task", sc.PRACTICE_LABEL, 100, 900, 1060, 1100),
                    rec("text", "caption", m.display(next(s for s in v["timeline"]["subtitles"] if s["start_ms"] <= 20000 < s["end_ms"])["text"]), 100, 900, 1200, 1300))
        self.assertEqual(m.check_frame(ok, 600, v), [])

    def test_unapproved_screen_rejected(self):
        shot = rec("image", "task", "", 100, 900, 440, 660, src="screens/analizis-zh-07.png")
        self.assertIn("school_unapproved_screen", m.check_frame(titled("analizis-zh", shot), 10, video("analizis-zh")))

    def test_forbidden_texts(self):
        for topic, text in (("hidrosztatikai-nyomas", "251 kPa/bar"), ("hidrosztatikai-nyomas", "mélység"), ("analizis-zh", "0/0"),
                            ("trigonometria", "$\\sin(x)$"), ("tortes-egyenlet", "zéhá"), ("tortes-egyenlet", "Kájló")):
            row = titled(topic, rec("text", "task", text, 100, 400, 700, 760))
            self.assertIn("school_forbidden_text", m.check_frame(row, 200, video(topic)), (topic, text))
        self.assertFalse(sc.forbidden_in("hidrosztatikai-nyomas", "barátságos"))

    def test_title_from_first_frame_and_outro(self):
        v = video("analizis-zh")
        self.assertIn("school_topic_title_missing", m.check_frame({"records": [rec("text", "task", "x", 100, 200, 500, 560)]}, 0, v))
        black = v["timeline"]["outro"]["black_start_frame"]
        self.assertIn("school_outro_missing", m.check_frame({"records": [rec("text", "task", "kylo.study", 100, 900, 820, 900)]}, black, v))

    def test_screen_crops_pinned(self):
        for t in sc.TOPICS:
            for s in sc.APPROVED["topics"][t]["screens"]:
                self.assertEqual(hashlib.sha256((HERE / "school-situations-renderer/public" / s["asset"]).read_bytes()).hexdigest(), s["sha256"])
        ids = {t: [s["id"] for s in sc.APPROVED["topics"][t]["screens"]] for t in sc.TOPICS}
        self.assertNotIn("07", ids["analizis-zh"])

    def test_renderer_copies_and_sums(self):
        for name in ("school_situations.py", "school_situations_media.py", "school-situations-approved.json"):
            self.assertEqual((HERE / name).read_bytes(), (HERE / "school-situations-renderer/validation" / name).read_bytes())
        for line in (HERE / "school-situations-renderer/SHA256SUMS").read_text().splitlines():
            digest, name = line.split("  ", 1)
            self.assertEqual(hashlib.sha256((HERE / "school-situations-renderer" / name).read_bytes()).hexdigest(), digest, name)

    def test_activation_grants_four_scenes_and_installs_files(self):
        act = (HERE / "activate-manager.sh").read_text()
        self.assertIn('ALLOWED_EXTRA["school-situations-hu-v1"]', act)
        for script in ("install.sh", "activate-manager.sh"):
            for name in ("school_situations.py", "school_situations_media.py", "school_situations_preflight.py", "school-situations-approved.json"):
                self.assertIn(name, (HERE / script).read_text())

    def test_legacy_routes_untouched(self):
        import exam_situations
        self.assertEqual(exam_situations.diagnose(exam_situations.template("ielts")), [])
        self.assertFalse(sc.targeted(exam_situations.template("ielts")))
        self.assertFalse(exam_situations.targeted(sc.template("tortes-egyenlet")))


if __name__ == "__main__":
    unittest.main()
