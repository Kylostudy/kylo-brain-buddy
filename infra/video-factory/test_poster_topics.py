import copy
import hashlib
import json
import unittest
import uuid
from pathlib import Path

import poster_topics as ex
import recipe_runtime as rr
from contract import digest

HERE = Path(__file__).parent


def cmd(op, payload):
    return {"schema_version":1, "delivery_id":str(uuid.uuid4()), "operation":op, "payload":payload}


class PosterTopics(unittest.TestCase):
    def test_contract_pinned_and_scope(self):
        self.assertEqual(hashlib.sha256((HERE / "poster-topics-v1-contract.json").read_bytes()).hexdigest(), ex.CONTRACT_SHA256)
        videos = [v for r in ex.ORDER for v in ex.template(r)["videos"]]
        self.assertEqual(len(ex.ORDER), 10)
        self.assertEqual(len(videos), 260)
        self.assertNotIn("zh", {v["language"] for v in videos})
        self.assertIn("ru", {v["language"] for v in videos})

    def test_validator_copies_match(self):
        for name in ("poster-topics-v1-contract.json", "poster_topics.py", "poster_topics_media.py", "contract.py"):
            self.assertEqual((HERE / name).read_bytes(), (HERE / "poster-topics-renderer" / "validation" / name).read_bytes(), name)

    def test_every_video_validates(self):
        for r in ex.ORDER:
            m = ex.template(r)
            self.assertEqual(ex.diagnose(m), [])
            for v in m["videos"]:
                ex.validate_request({"manifest":m, "video":v})

    def test_hungarian_slogan_owner_decision(self):
        hu = [v for r in ex.ORDER for v in ex.template(r)["videos"] if v["language"] == "hu"]
        self.assertEqual({v["brand_slogan"] for v in hu}, {"a te AI magántanárod"})

    def test_overlay_only_on_ielts(self):
        for r in ex.ORDER:
            for v in ex.template(r)["videos"]:
                has = any(s["overlay"] for s in v["scenes"])
                self.assertEqual(has, v["kind"] == "ielts", v["video_id"])
        m = ex.template(ex.ORDER[4])
        m["videos"][0]["scenes"][0]["overlay"] = ["x", "y"]
        self.assertIn("pt_overlay_not_allowed", {e["code"] for e in ex.video_errors(m["videos"][0])})

    def test_invented_percentage_rejected(self):
        m = ex.template(ex.ORDER[0])
        m["videos"][0]["poster_texts"]["footer"] = "85% pass"
        self.assertIn("pt_invented_percentage", {e["code"] for e in ex.video_errors(m["videos"][0])})

    def test_chinese_language_not_allowed(self):
        v = copy.deepcopy(ex.template(ex.ORDER[0])["videos"][1]); v["language"] = "zh"
        self.assertIn("pt_language_not_allowed", {e["code"] for e in ex.video_errors(v)})

    def test_single_hu_trial_only(self):
        good = {"recipe_id":ex.TRIAL["recipe_id"], "version":"v1", "video_id":"poster-topics-20261214-v1-01-hu", "preflight_event_id":str(uuid.uuid4())}
        ex.validate_command(cmd("trial", good))
        for change in ({"video_id":"poster-topics-20261214-v1-01-en"}, {"recipe_id":ex.ORDER[1]}):
            with self.assertRaises(ValueError):
                ex.validate_command(cmd("trial", dict(good, **change)))

    def test_series_requires_owner_approval(self):
        p = {"recipe_id":ex.ORDER[0], "version":"v1", "preflight_event_id":str(uuid.uuid4()),
             "approval":{"approval_id":str(uuid.uuid4()), "recipe_sha256":digest(ex.template(ex.ORDER[0])), "trial_receipt_sha256":"a" * 64, "approved_at":1, "owner_authorized":True}}
        ex.validate_command(cmd("start_series", p))
        bad = copy.deepcopy(p); bad["approval"]["owner_authorized"] = False
        with self.assertRaises(ValueError):
            ex.validate_command(cmd("start_series", bad))

    def test_number_normalization_registers_exact_recipe(self):
        m = json.loads(json.dumps(ex.template(ex.ORDER[0])).replace(".0,", ","))
        c = cmd("register_recipe", m)
        rr.validate_command(c)
        self.assertEqual(digest(c["payload"]), digest(ex.template(ex.ORDER[0])))


if __name__ == "__main__":
    unittest.main()
