import json
import io
from contextlib import redirect_stdout
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from contract import canonical, digest
import free_exam_posters_v4 as ex
import poster_v4_approval_audit as audit
from state import State
from test_free_exam_posters_v4 import command


class Archive:
    def verify(self, receipt):
        return True


class ApprovalAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'state.sqlite3'
        self.state = State(self.path, Archive())
        for day in ex.DAYS:
            self.state.apply(command('register_recipe', ex.template(day)))
        self.receipt = {'schema_version': 1, 'storage_type': 'local',
                        'object_key': ex.REUSED['object_key'], 'sha256': ex.REUSED['sha256'],
                        'bytes': 801188, 'media': {'full_decode': True, 'audio_present': True,
                        'width': 1080, 'height': 1920, 'duration_ms': 19133,
                        'free_exam_poster_v3': {'speech_speed': 1.0, 'unchanged_clips': True}}}
        with self.state.transaction() as db:
            db.execute("INSERT INTO jobs(id,recipe,version,mode,status,trial_receipt) VALUES(?,?,?,?,?,?)",
                       ('trial-id', ex.REUSED['recipe_id'], ex.REUSED['version'], 'trial', 'completed', canonical(self.receipt).decode()))

    def read(self):
        db = sqlite3.connect(self.path.as_uri() + '?mode=ro', uri=True)
        db.row_factory = sqlite3.Row
        try:
            db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN')
            return audit.audit(db, Archive())
        finally:
            db.close()

    def test_reports_all_seven_receipt_mismatches_without_changing_receipt(self):
        before = self.path.read_bytes()
        result = self.read()
        self.assertEqual(len(result['days']), 7)
        self.assertTrue(all('trial_receipt_sha256_matches' in d['all_failed_conditions'] for d in result['days']))
        self.assertEqual(result['trial']['original_stored_json'], canonical(self.receipt).decode())
        self.assertEqual(result['trial']['canonical_sha256'], digest(self.receipt))
        self.assertEqual(self.path.read_bytes(), before)

    def test_preserves_numeric_spelling_in_original_receipt_hash(self):
        changed = json.loads(canonical(self.receipt))
        changed['media']['free_exam_poster_v3']['speech_speed'] = 1
        self.assertNotEqual(digest(changed), digest(self.receipt))
        self.assertEqual(self.read()['trial']['canonical_sha256'], digest(self.receipt))

    def test_missing_trial_fails_all_days_and_does_not_export_fake_receipt(self):
        with self.state.transaction() as db:
            db.execute("DELETE FROM jobs WHERE id='trial-id'")
        result = self.read()
        self.assertEqual(result['trial_rows'], 0)
        self.assertNotIn('trial', result)
        self.assertTrue(all(not d['installed_approval_check']['ok'] for d in result['days']))

    def test_all_seven_exact_bindings_pass_installed_approval_rule(self):
        with patch.object(audit, 'SENT_RECEIPT', digest(self.receipt)):
            result = self.read()
        self.assertTrue(all(d['installed_approval_check']['ok'] for d in result['days']))
        self.assertEqual(result['days'][0]['expected_recipe_sha256'], '748aae37a740760a56083502e4c70cabed1a02c280b390aa5983fe0e2f1c8f52')
        self.assertTrue(all(d['approval_evidence'] == 'proposed_per_day_binding_not_received' for d in result['days'][1:]))
        self.assertFalse(result['days'][1]['prior_days_completed'])

    def test_rejected_delivery_is_durable_and_creates_no_series_job(self):
        cmd = {'schema_version': 1, 'delivery_id': audit.DELIVERY, 'operation': 'start_series',
               'payload': {'recipe_id': ex.recipe_id(1), 'version': 'v4', 'preflight_event_id': audit.EVENT,
                           'approval': {'approval_id': 'cf575520-449a-457a-8176-7e6c604cb820',
                                        'owner_authorized': True, 'recipe_sha256': audit.SENT_RECIPE,
                                        'trial_receipt_sha256': audit.SENT_RECEIPT, 'approved_at': audit.APPROVED_AT}}}
        self.state.reject(cmd, 'fep_owner_trial_approval_required')
        before = self.path.read_bytes()
        result = self.read()
        self.assertTrue(result['rejected_delivery']['no_series_job_evidence_confirmed'])
        self.assertEqual(self.state.apply(cmd)['error'], 'fep_owner_trial_approval_required')
        self.assertFalse(result['production_started_by_audit'])
        self.assertEqual(self.path.read_bytes(), before)

    def test_existing_series_job_blocks_no_job_claim(self):
        with self.state.transaction() as db:
            db.execute("INSERT INTO jobs(id,recipe,version,mode,status,cursor) VALUES(?,?,?,?,?,?)",
                       ('series-id', ex.recipe_id(1), 'v4', 'series', 'queued', 1))
        result = self.read()
        self.assertFalse(result['rejected_delivery']['monday_series_job_absent'])
        self.assertFalse(result['rejected_delivery']['no_series_job_evidence_confirmed'])

    def test_full_receipt_export_blocks_unknown_fields_and_secret_values(self):
        self.assertTrue(audit.public_receipt(self.receipt))
        self.assertFalse(audit.public_receipt({**self.receipt, 'token': 'private'}))
        self.assertFalse(audit.public_receipt({**self.receipt, 'storage_type': 'https://private.example'}))

    def test_future_approval_time_reports_each_day_without_changing_it(self):
        with patch.object(audit, 'APPROVED_AT', 9999999999), patch.object(audit, 'SENT_RECEIPT', digest(self.receipt)):
            result = self.read()
        self.assertTrue(all('approved_at_in_range' in d['all_failed_conditions'] for d in result['days']))
        self.assertTrue(all(d['installed_approval_check']['code'] == 'fep_approval_time' for d in result['days']))

    def test_archive_failure_is_independently_reported_even_with_wrong_media_identity(self):
        with self.state.transaction() as db:
            wrong = {**self.receipt, 'bytes': 1}
            db.execute("UPDATE jobs SET trial_receipt=? WHERE id='trial-id'", (canonical(wrong).decode(),))
        with patch.object(Archive, 'verify', return_value=False):
            result = self.read()
        self.assertFalse(result['trial']['bytes_match'])
        self.assertFalse(result['independent_archive_readback']['ok'])

    def test_standalone_main_reads_snapshot_without_creating_archive_or_modifying_database(self):
        config_path = Path(self.tmp.name) / 'config.json'
        missing_archive = Path(self.tmp.name) / 'not-created-archive'
        config_path.write_text(json.dumps({'work_root': self.tmp.name, 'archive_root': str(missing_archive),
                                          'renderers': {ex.RENDERER: {'image': audit.EXPECTED_IMAGE}}}))
        before = self.path.read_bytes()
        output = io.StringIO()
        def path(value):
            return config_path if value == '/etc/kylo-video-factory/config.json' else Path(value)
        with patch.object(audit, 'Path', side_effect=path), redirect_stdout(output):
            audit.main()
        result = json.loads(output.getvalue())
        self.assertTrue(result['configured_image_matches'])
        self.assertEqual(len(result['days']), 7)
        self.assertFalse(missing_archive.exists())
        self.assertEqual(self.path.read_bytes(), before)

    def test_actual_vps_receipt_reproduces_sent_hash_only_after_number_reformatting(self):
        original = (Path(__file__).parent / 'poster-v3-approved-receipt-test.json').read_bytes()
        receipt = json.loads(original)
        self.assertEqual(digest(receipt), 'feb2b130a58878efbd208b6df69be8e26a1c3d98fe4038df17eb6581cd956d8c')
        self.assertEqual(canonical(receipt), original)
        self.assertEqual(receipt['media']['free_exam_poster_v3']['speech_speed'], 1.0)
        receipt['media']['free_exam_poster_v3']['speech_speed'] = 1
        self.assertEqual(digest(receipt), '8a743b15b3fe4682e67c88507eb791e6503139c14e8b9ead45aed32f6268f3db')

    def test_actual_original_receipt_binding_passes_all_seven_installed_approval_checks(self):
        original = (Path(__file__).parent / 'poster-v3-approved-receipt-test.json').read_text()
        with self.state.transaction() as db:
            db.execute("UPDATE jobs SET trial_receipt=? WHERE id='trial-id'", (original,))
        before = self.path.read_bytes()
        with patch.object(audit, 'SENT_RECEIPT', 'feb2b130a58878efbd208b6df69be8e26a1c3d98fe4038df17eb6581cd956d8c'):
            result = self.read()
        self.assertEqual(len(result['days']), 7)
        self.assertTrue(all(d['installed_approval_check']['ok'] for d in result['days']))
        self.assertTrue(all(not d['all_failed_conditions'] for d in result['days']))
        self.assertEqual(result['trial']['original_stored_json'], original)
        self.assertEqual(self.path.read_bytes(), before)

    def test_actual_wrong_receipt_binding_is_rejected_for_every_day(self):
        original = (Path(__file__).parent / 'poster-v3-approved-receipt-test.json').read_text()
        with self.state.transaction() as db:
            db.execute("UPDATE jobs SET trial_receipt=? WHERE id='trial-id'", (original,))
        result = self.read()
        self.assertTrue(all(d['all_failed_conditions'] == ['trial_receipt_sha256_matches'] for d in result['days']))
        self.assertTrue(all(d['installed_approval_check']['code'] == 'fep_owner_trial_approval_required' for d in result['days']))


if __name__ == '__main__':
    unittest.main()