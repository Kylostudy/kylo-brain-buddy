import copy, hashlib, json, unittest
from pathlib import Path
import school_situations as v1
import school_situations_v2 as sc
import school_situations_v2_media as m
from recipe_runtime import validate_recipe, validate_command

HERE = Path(__file__).parent
UUID = "8a6e2b55-4f4c-4b8e-9e4e-6a5f3d2c1b0a"


def rec(kind, role, text, l, r, t, b, **extra):
    return {"kind": kind, "role": role, "text": text, "left": l, "right": r, "top": t, "bottom": b, **extra}


def titled(topic, *more):
    a, b = sc.APPROVED["topics"][topic]["title"]
    return {"records": [rec("text", "title", a, 90, 500, 250, 320), rec("text", "title", b, 90, 500, 330, 380), *more]}


def video(topic):
    return sc.template(topic)["videos"][0]


class SchoolSituationsV2(unittest.TestCase):
    def test_three_ready_trials_validate_and_route_to_v2(self):
        self.assertEqual(sc.READY, ("tortes-egyenlet", "analizis-zh", "hidrosztatikai-nyomas"))
        for t in sc.READY:
            r = sc.template(t)
            self.assertEqual((r["version"], r["renderer"]), ("v2", "school-situations-hu-v2"))
            self.assertEqual(sc.diagnose(r), [])
            validate_recipe(r)

    def test_trig_pending_owner_audio(self):
        r = v1.template("trigonometria")
        r.update(version="v2", renderer=sc.RENDERER)
        self.assertIn("school_v2_audio_pending_owner_review", [e["code"] for e in sc.diagnose(r)])
        with self.assertRaisesRegex(ValueError, "school_trial_invalid"):
            validate_command({"operation": "trial", "payload": {"recipe_id": sc.recipe_id("trigonometria"), "version": "v2"}})

    def test_audio_and_timing_identical_to_v1(self):
        for t in sc.READY:
            self.assertEqual(sc.APPROVED["topics"][t]["files"], v1.APPROVED["topics"][t]["files"])
            self.assertEqual(sc.APPROVED["topics"][t]["timeline"], v1.APPROVED["topics"][t]["timeline"])

    def test_v1_recipes_still_route_to_v1(self):
        r = v1.template("tortes-egyenlet")
        self.assertFalse(sc.targeted(r))
        self.assertEqual(v1.diagnose(r), [])
        validate_recipe(r)

    def test_every_crop_text_at_least_44px(self):
        for t in sc.TOPICS:
            self.assertEqual(sc.screen_errors(t), [])
            for s in sc.APPROVED["topics"][t]["screens"]:
                self.assertGreaterEqual(48 * 845 / (s["crop"][2] - s["crop"][0]), 44, s["id"])

    def test_small_screen_rejected(self):
        v = video("analizis-zh")
        small = rec("image", "task", "", 100, 600, 400, 900, src="screens/analizis-zh-03.png")
        self.assertIn("school_screen_text_too_small", m.check_frame(titled("analizis-zh", small), 200, v))
        full = rec("image", "task", "", 85, 930, 400, 1120, src="screens/analizis-zh-03.png")
        self.assertNotIn("school_screen_text_too_small", m.check_frame(titled("analizis-zh", full), 200, v))
        spec = copy.deepcopy(sc.APPROVED["topics"]["analizis-zh"]["screens"][0])
        spec["crop"] = [0, 0, 1170, spec["height"]]
        old = sc.APPROVED["topics"]["analizis-zh"]["screens"][0]
        sc.APPROVED["topics"]["analizis-zh"]["screens"][0] = spec
        try:
            self.assertIn("school_screen_text_too_small", [e["code"] for e in sc.screen_errors("analizis-zh")])
        finally:
            sc.APPROVED["topics"]["analizis-zh"]["screens"][0] = old

    def test_gold_outro_without_caption_or_duplicates(self):
        t = "tortes-egyenlet"
        v, q = video(t), sc.APPROVED["topics"][t]["comment_question"]
        gold = sc.APPROVED["topics"][t]["timeline"]["outro"]["gold_start_frame"] + 20
        clean = {"records": [rec("text", "task", sc.CTA, 110, 900, 850, 980), rec("text", "task", q, 110, 900, 995, 1100)]}
        self.assertEqual(m.check_frame(clean, gold, v), [])
        cap = copy.deepcopy(clean); cap["records"].append(rec("text", "caption", "Próbáld ki tizennégy napig ingyen.", 100, 900, 1200, 1300))
        self.assertIn("school_outro_duplicate_text", m.check_frame(cap, gold, v))
        dup = copy.deepcopy(clean); dup["records"].append(rec("text", "task", q, 110, 900, 600, 700))
        self.assertIn("school_outro_duplicate_text", m.check_frame(dup, gold, v))

    def test_first_trial_and_series(self):
        self.assertEqual(sc.FIRST_TRIAL, "tortes-egyenlet")
        self.assertIn('"school-situations-hu-v2":', (HERE / "state.py").read_text().replace('== "school-situations-hu-v2":', '"school-situations-hu-v2":'))
        with self.assertRaisesRegex(ValueError, "trial_only_recipe"):
            validate_command({"operation": "start_series", "payload": {"recipe_id": sc.recipe_id("analizis-zh"), "version": "v2"}})
        raw = {"schema_version": 1, "delivery_id": UUID, "operation": "register_recipe", "payload": sc.template("hidrosztatikai-nyomas")}
        self.assertIs(validate_command(raw), raw)

    def test_crops_pinned_and_sources_from_v2_package(self):
        for t in sc.TOPICS:
            for s in sc.APPROVED["topics"][t]["screens"]:
                b = (HERE / "school-situations-v2-renderer/public" / s["asset"]).read_bytes()
                self.assertEqual(hashlib.sha256(b).hexdigest(), s["sha256"])
                self.assertEqual(sc.APPROVED["screenshots_sha256"][s["source"]], s["source_sha256"])

    def test_renderer_copies_sums_and_wiring(self):
        for name in ("school_situations_v2.py", "school_situations_v2_media.py", "school-situations-v2-approved.json"):
            self.assertEqual((HERE / name).read_bytes(), (HERE / "school-situations-v2-renderer/validation" / name).read_bytes())
        for line in (HERE / "school-situations-v2-renderer/SHA256SUMS").read_text().splitlines():
            digest, name = line.split("  ", 1)
            self.assertEqual(hashlib.sha256((HERE / "school-situations-v2-renderer" / name).read_bytes()).hexdigest(), digest, name)
        self.assertIn('ALLOWED_EXTRA["school-situations-hu-v2"]', (HERE / "activate-manager.sh").read_text())
        for script in ("install.sh", "activate-manager.sh"):
            for name in ("school_situations_v2.py", "school_situations_v2_media.py", "school_situations_v2_preflight.py", "school-situations-v2-approved.json"):
                self.assertIn(name, (HERE / script).read_text())

    def test_v1_files_untouched(self):
        for name in ("school_situations.py", "school_situations_media.py", "school-situations-approved.json"):
            self.assertEqual((HERE / name).read_bytes(), (HERE / "school-situations-renderer/validation" / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
