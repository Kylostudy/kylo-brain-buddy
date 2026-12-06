import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import free_exam_posters_v2 as old
import free_exam_posters_v3 as ex
import free_exam_posters_v3_preflight as preflight
import free_exam_posters_v3_state as gates
from contract import digest
from recipe_runtime import validate_command
from state import State

IMAGE = 'sha256:' + 'a' * 64


def command(operation, payload):
    return {'schema_version':1, 'delivery_id':str(uuid.uuid4()), 'operation':operation, 'payload':payload}


class ReleaseTests(unittest.TestCase):
    def test_owner_slogan_is_exact(self):
        self.assertEqual(ex.template(1)['videos'][0]['brand_slogan'], 'az AI magántanárod')
        self.assertEqual(ex.CONTRACT['visual']['brand_slogan'], 'az AI magántanárod')

    def test_only_one_new_hungarian_trial(self):
        self.assertEqual(ex.TRIAL, {'recipe_id':'free-exam-posters-20261207-01-v3', 'version':'v3', 'video_id':'free-exam-posters-20261207-v3-01-hu'})
        self.assertEqual(ex.LANGUAGES, ('hu',))
        self.assertEqual(len(ex.RECIPES), 1)
        self.assertNotEqual(ex.TRIAL, old.TRIAL)

    def test_original_media_and_timing_unchanged(self):
        a=old.template(1);b=ex.template(1)
        self.assertEqual(a['files'], b['files'])
        self.assertEqual(a['videos'][0]['scenes'], b['videos'][0]['scenes'])
        self.assertEqual(a['videos'][0]['timing'], b['videos'][0]['timing'])
        self.assertEqual(b['videos'][0]['frames'], 574)

    def test_contract_hash_is_exact_download_bytes(self):
        self.assertEqual(ex.CONTRACT_SHA256, hashlib.sha256(ex.CONTRACT_PATH.read_bytes()).hexdigest())
        root=Path(ex.__file__).parent/'free-exam-posters-v3-renderer'/'validation'
        for name in ('free-exam-posters-v3-contract.json','free_exam_posters_v3.py','free_exam_posters_v3_media.py'):
            self.assertEqual((root/name).read_bytes(), (Path(ex.__file__).parent/name).read_bytes())

    def test_all_mismatches_are_reported_together(self):
        recipe=ex.template(1)
        recipe['videos'][0]['brand_slogan']='AI magántanárod'
        recipe['videos'][0]['opening_display_name']='WRONG'
        errors=ex.diagnose(recipe)
        self.assertEqual(len(errors), 2)
        slogan=next(e for e in errors if e['field'].endswith('.brand_slogan'))
        self.assertEqual(slogan['expected'], 'az AI magántanárod')
        self.assertEqual(slogan['received'], 'AI magántanárod')

    def test_no_series_or_old_trial_allowed(self):
        with self.assertRaisesRegex(ValueError, 'fep_v3_trial_only'):
            validate_command(command('start_series', dict(ex.TRIAL, preflight_event_id=str(uuid.uuid4()))))
        with self.assertRaises(ValueError):
            ex.validate_command(command('trial', dict(old.TRIAL, preflight_event_id=str(uuid.uuid4()))))


class RendererTests(unittest.TestCase):
    def test_preflight_executes_same_adapter_validator(self):
        real_run=subprocess.run
        def execute(args, **kwargs):
            self.assertIn('--read-only', args)
            self.assertEqual(args[args.index('--network')+1], 'none')
            code=args[-1].replace('/app/validation',str(Path(ex.__file__).parent/'free-exam-posters-v3-renderer'/'validation'))
            return real_run([sys.executable,'-c',code],**kwargs)
        with patch.object(preflight.subprocess, 'run', side_effect=execute):
            evidence, errors=preflight.renderer_validation(IMAGE, [ex.template(1)])
        self.assertEqual(errors, [])
        self.assertEqual(evidence[0]['recipe_sha256'], digest(ex.template(1)))
        self.assertEqual(evidence[0]['contract_sha256'], ex.CONTRACT_SHA256)
        self.assertIs(evidence[0]['ok'], True)

    def test_wrong_slogan_and_other_field_cannot_pass_preflight(self):
        real_run=subprocess.run
        def execute(args, **kwargs):
            code=args[-1].replace('/app/validation',str(Path(ex.__file__).parent/'free-exam-posters-v3-renderer'/'validation'))
            return real_run([sys.executable,'-c',code],**kwargs)
        recipe=ex.template(1);recipe['videos'][0]['brand_slogan']='AI magántanárod';recipe['videos'][0]['opening_display_name']='WRONG'
        with patch.object(preflight.subprocess, 'run', side_effect=execute):
            evidence, errors=preflight.renderer_validation(IMAGE,[recipe])
        self.assertIs(evidence[0]['ok'], False)
        mismatches=[e for e in errors if e['code']=='fep_approved_value_mismatch']
        self.assertEqual(len(mismatches), 2)
        self.assertEqual(next(e for e in mismatches if e['field'].endswith('.brand_slogan'))['expected'], 'az AI magántanárod')

    def test_old_container_contract_is_rejected_even_if_recipe_accepted(self):
        row={'ok':True,'errors':[], 'contract_sha256':old.CONTRACT_SHA256, 'validator_sha256':ex.contract_export()['validator_sha256'], 'recipe_sha256':digest(ex.template(1))}
        result=subprocess.CompletedProcess([],0,stdout=json.dumps(row).encode())
        with patch.object(preflight.subprocess,'run',return_value=result):
            _, errors=preflight.renderer_validation(IMAGE,[ex.template(1)])
        self.assertIn('fep_renderer_contract_mismatch',[e['code'] for e in errors])

    def test_changed_validator_is_rejected_even_if_it_claims_success(self):
        row={'ok':True,'errors':[], 'contract_sha256':ex.CONTRACT_SHA256, 'validator_sha256':'0'*64, 'recipe_sha256':digest(ex.template(1))}
        result=subprocess.CompletedProcess([],0,stdout=json.dumps(row).encode())
        with patch.object(preflight.subprocess,'run',return_value=result):
            _, errors=preflight.renderer_validation(IMAGE,[ex.template(1)])
        self.assertIn('fep_renderer_validator_mismatch',[e['code'] for e in errors])

    def test_unavailable_renderer_fails_closed(self):
        with patch.object(preflight.subprocess,'run',side_effect=subprocess.CalledProcessError(1,['docker'])):
            evidence, errors=preflight.renderer_validation(IMAGE,[ex.template(1)])
        self.assertEqual(evidence, [])
        self.assertEqual(errors[0]['stage'], 'renderer_recipe_validation')

    def test_report_contract_hash_means_file_bytes_even_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=State(Path(tmp)/'state.db')
            with patch.object(preflight,'host_check',return_value={'image':None,'errors':[{'stage':'renderer_recipe_validation','code':'fep_recipe_invalid'}]}):
                report=preflight.run({'recipe_root':tmp},state)
            self.assertEqual(report['contract_sha256'],hashlib.sha256(ex.CONTRACT_PATH.read_bytes()).hexdigest())
            self.assertEqual(report['contract_export_sha256'],digest(ex.contract_export()))
            self.assertIs(report['ok'],False)
            self.assertIs(report['render_started'],False)
            with state.transaction() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0],0)


class GateTests(unittest.TestCase):
    def test_ack_requires_actual_renderer_evidence_and_matching_contract_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=State(Path(tmp)/'state.db')
            state.apply(command('register_recipe',ex.template(1)))
            report={'ok':True, 'contract_sha256':ex.CONTRACT_SHA256, 'contract_export_sha256':digest(ex.contract_export()), 'image':IMAGE, 'recipe_hashes':{ex.recipe_id(1):digest(ex.template(1))}}
            def ack(r):
                event=gates.record(state,r)
                with state.transaction() as db:db.execute('UPDATE outbox SET sent=1 WHERE id=?',(event,))
                return event
            event=ack(report)
            with self.assertRaisesRegex(ValueError,'fep_preflight_failed'):
                state.apply(command('trial',dict(ex.TRIAL,preflight_event_id=event)))
            report['renderer_validation']=[{'ok':True,'errors':[],'image':IMAGE,'contract_sha256':ex.CONTRACT_SHA256,'validator_sha256':ex.contract_export()['validator_sha256'],'recipe_sha256':digest(ex.template(1))}]
            event=ack(report)
            first=state.apply(command('trial',dict(ex.TRIAL,preflight_event_id=event)))
            second=state.apply(command('trial',dict(ex.TRIAL,preflight_event_id=event)))
            self.assertEqual(first['id'],second['id'])
            with state.transaction() as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0],1)
                report['contract_sha256']=digest(ex.contract_export())
            event=ack(report)
            with state.transaction() as db:
                with self.assertRaisesRegex(ValueError,'fep_preflight_failed'):gates.gate(state,db,event)


if __name__=='__main__':unittest.main()