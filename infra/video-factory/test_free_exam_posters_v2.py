import hashlib
import json
import tempfile
import unittest
import uuid
from pathlib import Path

import free_exam_posters as v1
import free_exam_posters_v2 as ex
import free_exam_posters_v2_media as media
import free_exam_posters_v2_state as gates
from contract import digest
from recipe_runtime import validate_command, validate_recipe
from state import State


def command(op, payload):
    return {'schema_version':1, 'delivery_id':str(uuid.uuid4()), 'operation':op, 'payload':payload}


class ContractTests(unittest.TestCase):
    def test_v1_contract_keeps_approved_checksum(self):
        self.assertEqual(hashlib.sha256(v1.CONTRACT_PATH.read_bytes()).hexdigest(), 'e19c68b63401421e7191cd4c5b8908ed24a775ddaf3e50500a74c74cea306df1')

    def test_all_five_original_clips_and_timing_are_identical(self):
        old=v1.template(1)['videos'][0];new=ex.template(1)['videos'][0]
        self.assertEqual(len(new['scenes']),5)
        self.assertEqual(new['scenes'],old['scenes'])
        self.assertEqual(new['timing'],old['timing'])
        self.assertEqual(new['frames'],574)
        old_files={f['key']:f for f in v1.template(1)['files']}
        self.assertEqual(ex.template(1)['files'],[old_files[f['key']] for f in ex.template(1)['files']])

    def test_single_hu_v2_recipe_has_distinct_archive_identity(self):
        self.assertEqual(len(ex.RECIPES),1)
        self.assertEqual(ex.LANGUAGES,('hu',))
        self.assertEqual(len(ex.template(1)['videos']),1)
        self.assertNotEqual(ex.TRIAL['recipe_id']+'/'+ex.VERSION+'/'+ex.TRIAL['video_id'],v1.TRIAL['recipe_id']+'/v1/'+v1.TRIAL['video_id'])
        validate_recipe(ex.template(1))

    def test_only_exact_v2_ielts_trial_can_start(self):
        p=dict(ex.TRIAL,preflight_event_id=str(uuid.uuid4()))
        validate_command(command('trial',p))
        for changes in ({'video_id':'free-exam-posters-20261207-v2-01-en'},{'version':'v1'},{'recipe_id':v1.recipe_id(1)}):
            with self.assertRaises(ValueError):validate_command(command('trial',dict(p,**changes)))

    def test_series_is_never_authorized_by_this_release(self):
        with self.assertRaisesRegex(ValueError,'fep_v2_trial_only'):
            validate_command(command('start_series',dict(ex.TRIAL,preflight_event_id=str(uuid.uuid4()))))

    def test_timing_change_is_rejected(self):
        r=ex.template(1);r['videos'][0]['scenes'][0]['frames']+=1
        with self.assertRaises(ValueError):validate_recipe(r)

    def test_js_number_normalization_preserves_pinned_recipe(self):
        r=ex.template(1);sent=json.loads(json.dumps(r).replace('.0,',',').replace('.0}','}'))
        c=command('register_recipe',sent);validate_command(c)
        self.assertEqual(digest(c['payload']),digest(r))


class GatesTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.state=State(Path(self.tmp.name)/'state.db')
        self.state.apply(command('register_recipe',ex.template(1)))
    def tearDown(self):self.tmp.cleanup()
    def ack(self,module=ex,state_module=gates):
        report={'ok':True,'contract_sha256':digest(module.contract_export()),'image':None,'recipe_hashes':{module.recipe_id(d):digest(module.template(d)) for d in module.DAYS}}
        event=state_module.record(self.state,report)
        with self.state.transaction() as db:db.execute('UPDATE outbox SET sent=1 WHERE id=?',(event,))
        return event
    def test_trial_requires_ack(self):
        with self.assertRaisesRegex(ValueError,'fep_preflight_ack_required'):
            self.state.apply(command('trial',dict(ex.TRIAL,preflight_event_id=str(uuid.uuid4()))))
    def test_old_campaign_preflight_cannot_authorize_v2(self):
        import free_exam_posters_state as old
        event=self.ack(v1,old)
        with self.assertRaisesRegex(ValueError,'fep_preflight_ack_required'):
            self.state.apply(command('trial',dict(ex.TRIAL,preflight_event_id=event)))
    def test_one_acked_trial_job_is_not_duplicated(self):
        event=self.ack();p=dict(ex.TRIAL,preflight_event_id=event)
        first=self.state.apply(command('trial',p));second=self.state.apply(command('trial',p))
        self.assertEqual(first['id'],second['id'])
        with self.state.transaction() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0],1)


    def test_campaign_identity_supplement_does_not_authorize_series(self):
        identities=json.loads((Path(ex.__file__).parent/'free-exam-posters-v2-identities.json').read_text())
        self.assertEqual(len(identities['identities']),27)
        self.assertEqual(identities['missing'],[])
        self.assertIs(ex.CONTRACT['campaign_followup']['series_authorized'],False)
        self.assertIn('189-video layout on new renderer',ex.CONTRACT['campaign_followup']['pending_checks'])


class FrameEvidenceTests(unittest.TestCase):
    def test_brand_box_center_and_font_evidence_are_enforced(self):
        v=ex.template(1)['videos'][0];s=v['scenes'][-1]
        def text(value,role,top,box):
            return {'kind':'text','role':'body','text':value,'left':200,'right':850,'top':top,'bottom':top+60,'font_px':54,'font_loaded':True,'brand_role':role,'box':box}
        rows=[text('kylo.study','domain',880,[150,850,780,130]),text(v['brand_slogan'],'slogan',1030,[150,1010,780,110]),{'kind':'image','left':440,'right':640,'top':540,'bottom':740}]
        self.assertEqual(media.check_frame({'records':rows},s['start_frame'],v),[])
        rows[0]['box']=[100,850,780,130]
        self.assertIn('fep_v2_brand_center',media.check_frame({'records':rows},s['start_frame'],v))
        rows[0]['box']=[150,850,780,130];rows[0]['font_loaded']=False
        self.assertIn('fep_v2_font_evidence',media.check_frame({'records':rows},s['start_frame'],v))


if __name__=='__main__':unittest.main()
