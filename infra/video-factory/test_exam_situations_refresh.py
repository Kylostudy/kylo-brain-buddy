import copy
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock, patch

import exam_situations as ex
from agent import Runner, refresh_exam_situations_renderer
from state import State


class ExamSituationsRefreshTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.config_path = self.root / 'config.json'
        self.reviewed_path = self.root / 'reviewed.json'
        self.entry = {'image': 'sha256:407e0d0e0393da22dbda6d0ebdde1c65ce1ba87bf213dd818d3f16cefccdf4a6',
                      'reviewed': True, 'scenes': ex.SCENES}
        self.config = {'renderers': {'legacy': {'image': 'unchanged'}},
                       'archive_root': str(self.root / 'archive'), 'cpus': 1, 'machine_secret': 'untouched'}
        self.original = copy.deepcopy(self.config)
        self.write(self.entry, self.entry)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, entry, reviewed):
        self.config_path.write_text(json.dumps({'renderers': {ex.RENDERER: entry}, 'cpus': 99}))
        self.reviewed_path.write_text(json.dumps({ex.RENDERER: reviewed}))

    def refresh(self, config=None):
        refresh_exam_situations_renderer(self.config if config is None else config,
                                         self.config_path, self.reviewed_path)

    def test_late_install_imports_only_three_scene_binding(self):
        self.refresh()
        expected = copy.deepcopy(self.original)
        expected['renderers'][ex.RENDERER] = self.entry
        self.assertEqual(self.config, expected)

    def test_invalid_bindings_leave_memory_untouched(self):
        for entry, reviewed in ((None, self.entry),
                                (self.entry, {**self.entry, 'image': 'sha256:' + 'e' * 64}),
                                ({**self.entry, 'reviewed': False}, {**self.entry, 'reviewed': False}),
                                ({**self.entry, 'scenes': [ex.SCENES[0]]}, {**self.entry, 'scenes': [ex.SCENES[0]]}),
                                ({**self.entry, 'image': 'mutable:latest'}, {**self.entry, 'image': 'mutable:latest'})):
            with self.subTest(entry=entry):
                self.write(entry, reviewed)
                with self.assertRaisesRegex(ValueError, '^renderer_review_required$'):
                    self.refresh()
                self.assertEqual(self.config, self.original)

    def test_existing_pin_cannot_be_replaced(self):
        self.config['renderers'][ex.RENDERER] = {**self.entry, 'image': 'sha256:' + 'e' * 64}
        before = copy.deepcopy(self.config)
        with self.assertRaisesRegex(ValueError, '^immutable_renderer_conflict$'):
            self.refresh()
        self.assertEqual(self.config, before)

    def test_missing_review_file_blocks_before_any_render_work(self):
        self.reviewed_path.unlink()
        state = Mock()
        runner = Runner(self.config, state)
        with patch('agent.refresh_exam_situations_renderer', side_effect=self.refresh):
            with self.assertRaises(FileNotFoundError):
                runner.render({'manifest': ex.template('ielts'), 'cursor': 0})
        state.monitor_video.assert_not_called()

    def test_all_three_registered_trials_reach_renderer_gate_after_late_install(self):
        state = Mock()
        state.output.return_value = None
        runner = Runner(self.config, state)
        # Stop at the first resource check, after the real renderer authorization gate.
        for exam in ('ielts', 'goethe-b2', 'toefl'):
            with self.subTest(exam=exam), \
                 patch('agent.refresh_exam_situations_renderer', side_effect=self.refresh), \
                 patch('agent.shutil.disk_usage', side_effect=RuntimeError('past_renderer_gate')):
                runner.config['work_root'] = str(self.root)
                with self.assertRaisesRegex(RuntimeError, '^past_renderer_gate$'):
                    runner.render({'manifest': ex.template(exam), 'cursor': 0})
                self.assertEqual(runner.config['renderers'][ex.RENDERER], self.entry)

    def test_retry_preserves_original_job_and_registered_recipe(self):
        state = State(self.root / 'state.sqlite3')
        def command(op, payload):
            return {'schema_version': 1, 'delivery_id': str(uuid.uuid4()), 'operation': op, 'payload': payload}
        recipe = ex.template('ielts')
        state.apply(command('register_recipe', recipe))
        trial = state.apply(command('trial', {'recipe_id': recipe['recipe_id'], 'version': 'v1'}))
        with state.transaction() as db:
            db.execute("UPDATE jobs SET status='blocked',attempts=1 WHERE id=?", (trial['id'],))
            before = dict(db.execute('SELECT * FROM recipes').fetchone())
        repeat = state.apply(command('trial', {'recipe_id': recipe['recipe_id'], 'version': 'v1'}))
        self.assertEqual(repeat, {'id': trial['id'], 'status': 'blocked'})
        result = state.apply(command('retry', {'job_id': trial['id']}))
        self.assertEqual(result, {'id': trial['id'], 'status': 'queued', 'cursor': 0, 'attempts': 1})
        with state.transaction() as db:
            self.assertEqual(dict(db.execute('SELECT * FROM recipes').fetchone()), before)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0], 1)


if __name__ == '__main__':
    unittest.main()