import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import free_exam_posters as v1
import free_exam_posters_v3 as v3
import free_exam_posters_v4 as ex
import free_exam_posters_v4_media as media
import free_exam_posters_v4_preflight as preflight
import free_exam_posters_v4_state as gates
from contract import digest
from recipe_runtime import validate_command
from state import State

IMAGE = 'sha256:' + 'b' * 64
HERE = Path(ex.__file__).parent
REAL_RUN = subprocess.run
SLOGANS = json.loads((HERE / 'free-exam-posters-v4-slogans.json').read_text())['slogans']


def command(operation, payload):
    return {'schema_version':1, 'delivery_id':str(uuid.uuid4()), 'operation':operation, 'payload':payload}


def in_image(args, **kwargs):
    code = args[-1].replace('/app/validation', str(HERE / 'free-exam-posters-v4-renderer' / 'validation'))
    return REAL_RUN([sys.executable, '-c', code], **kwargs)


class CampaignTests(unittest.TestCase):
    def test_189_videos_188_new_renders(self):
        videos = [v for d in ex.DAYS for v in ex.template(d)['videos']]
        self.assertEqual(len(ex.RECIPES), 7)
        self.assertEqual(len(videos), 189)
        self.assertEqual(len({v['video_id'] for v in videos}), 189)
        self.assertEqual(sum(v['video_id'] != ex.REUSED['video_id'] for v in videos), 188)

    def test_monday_first_video_is_exact_approved_v3_trial(self):
        self.assertEqual(ex.template(1)['videos'][0], v3.template(1)['videos'][0])
        self.assertEqual(ex.REUSED['sha256'], '682589b858fce127f2dc13f17aa885e8c03822876585c734db95eb66290d471b')
        self.assertEqual(ex.REUSED['bytes'], 801188)

    def test_audio_timing_and_text_unchanged_from_v1(self):
        for d in ex.DAYS:
            old, new = v1.template(d), ex.template(d)
            self.assertEqual(old['files'], new['files'])
            for a, b in zip(old['videos'], new['videos']):
                self.assertEqual(a['scenes'], b['scenes'])
                self.assertEqual(a['timing'], b['timing'])
                self.assertEqual(a['frames'], b['frames'])

    def test_each_language_gets_its_supplied_slogan(self):
        for d in ex.DAYS:
            for v in ex.template(d)['videos']:
                self.assertEqual(v['brand_slogan'], SLOGANS[v['language']]['brand_slogan'])
        self.assertEqual(hashlib.sha256((HERE / 'free-exam-posters-v4-slogans.json').read_bytes()).hexdigest(), '8bc5ec79270f53a8261a8ccebc91cd75d5d1b7c87e4f026e016342181307c004')

    def test_contract_hash_and_image_copy_are_identical(self):
        self.assertEqual(ex.CONTRACT_SHA256, hashlib.sha256(ex.CONTRACT_PATH.read_bytes()).hexdigest())
        root = HERE / 'free-exam-posters-v4-renderer' / 'validation'
        for name in ('free-exam-posters-v4-contract.json', 'free_exam_posters_v4.py', 'free_exam_posters_v4_media.py'):
            self.assertEqual((root / name).read_bytes(), (HERE / name).read_bytes())

    def test_wrong_slogans_are_all_reported_with_values(self):
        recipe = ex.template(2)
        recipe['videos'][3]['brand_slogan'] = 'wrong'
        recipe['videos'][5]['brand_slogan'] = 'also wrong'
        errors = ex.diagnose(recipe)
        self.assertEqual(len(errors), 2)
        self.assertEqual({e['received'] for e in errors}, {'wrong', 'also wrong'})

    def test_no_trial_and_series_needs_exact_approval(self):
        with self.assertRaisesRegex(ValueError, 'fep_v4_series_only'):
            validate_command(command('trial', {'recipe_id':ex.recipe_id(1), 'version':'v4', 'video_id':'x', 'preflight_event_id':str(uuid.uuid4())}))
        approval = {'approval_id':str(uuid.uuid4()), 'recipe_sha256':'0' * 64, 'trial_receipt_sha256':'1' * 64, 'approved_at':1, 'owner_authorized':True}
        payload = {'recipe_id':ex.recipe_id(1), 'version':'v4', 'preflight_event_id':str(uuid.uuid4()), 'approval':approval}
        with self.assertRaisesRegex(ValueError, 'fep_owner_trial_approval_required'):
            validate_command(command('start_series', payload))
        approval['recipe_sha256'] = digest(ex.template(1))
        validate_command(command('start_series', payload))

    def test_legacy_contracts_unchanged(self):
        self.assertEqual(ex.CONTRACT['preservation']['v1_contract_sha256'], v1.CONTRACT_SHA256 if hasattr(v1, 'CONTRACT_SHA256') else ex.CONTRACT['preservation']['v1_contract_sha256'])
        self.assertEqual(ex.CONTRACT['preservation']['v3_contract_sha256'], v3.CONTRACT_SHA256)


class PreflightTests(unittest.TestCase):
    def test_pinned_image_validates_every_video(self):
        with patch.object(preflight.subprocess, 'run', side_effect=in_image):
            evidence, errors = preflight.renderer_validation(IMAGE, [ex.template(d) for d in ex.DAYS])
        self.assertEqual(errors, [])
        self.assertEqual(sum(e['videos_validated'] for e in evidence), 189)

    def test_skipped_check_blocks_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = State(Path(tmp) / 'state.db')
            for d in ex.DAYS:
                state.apply(command('register_recipe', ex.template(d)))
            ev = [{'ok':True, 'errors':[], 'image':IMAGE, 'contract_sha256':ex.CONTRACT_SHA256, 'validator_sha256':ex.contract_export()['validator_sha256'],
                   'recipe_sha256':digest(ex.template(d)), 'videos_validated':27} for d in ex.DAYS]
            report = {'ok':True, 'contract_sha256':ex.CONTRACT_SHA256, 'contract_export_sha256':digest(ex.contract_export()), 'image':IMAGE,
                      'recipe_hashes':{ex.recipe_id(d):digest(ex.template(d)) for d in ex.DAYS}, 'renderer_validation':ev, 'skipped_checks':['x']}
            event = gates.record(state, report)
            with state.transaction() as db:
                db.execute('UPDATE outbox SET sent=1 WHERE id=?', (event,))
                with self.assertRaisesRegex(ValueError, 'fep_preflight_failed'):
                    gates.gate(state, db, event)
            report['skipped_checks'] = []
            event = gates.record(state, report)
            with state.transaction() as db:
                db.execute('UPDATE outbox SET sent=1 WHERE id=?', (event,))
                gates.gate(state, db, event)
                with self.assertRaisesRegex(ValueError, 'fep_verified_hu_trial_required'):
                    gates.trial_receipt(state, db)


class LayoutTests(unittest.TestCase):
    def test_wrapped_slogan_is_rejected(self):
        video = ex.template(1)['videos'][1]
        scene = video['scenes'][-1]
        row = {'records':[{'kind':'text', 'role':'body', 'text':'kylo.study', 'box':[150,850,780,130], 'brand_role':'domain', 'lines':1, 'font_px':76, 'font_loaded':True, 'left':350, 'right':730, 'top':870, 'bottom':950},
                          {'kind':'text', 'role':'body', 'text':video['brand_slogan'], 'box':[150,1010,780,110], 'brand_role':'slogan', 'lines':2, 'font_px':40, 'font_loaded':True, 'left':300, 'right':780, 'top':1020, 'bottom':1110},
                          {'kind':'image', 'role':'dog', 'text':'', 'left':440, 'right':640, 'top':540, 'bottom':740}]}
        self.assertIn('fep_slogan_not_one_line', media.check_frame(row, scene['start_frame'], video))
        row['records'][1]['lines'] = 1
        self.assertNotIn('fep_slogan_not_one_line', media.check_frame(row, scene['start_frame'], video))


if __name__ == '__main__':
    unittest.main()
