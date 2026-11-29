import copy
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest
import uuid
from unittest.mock import patch
import exam_situations_i18n as ex
import exam_situations as hu
import exam_situations_i18n_media as media
import exam_situations_i18n_preflight as preflight
import exam_situations_i18n_state as gates
from recipe_runtime import validate_recipe,validate_command
from contract import canonical,digest
from state import State

HERE=Path(__file__).parent

def command(op,p): return {'schema_version':1,'delivery_id':str(uuid.uuid4()),'operation':op,'payload':p}

class Archive:
    def __init__(self): self.receipts=[]
    def verify(self,r): return r in self.receipts

class I18nRules(unittest.TestCase):
    def test_exact_26_languages_include_only_scoped_ru_zh(self):
        self.assertEqual(len(ex.LANGUAGES),26);self.assertIn('ru',ex.LANGUAGES);self.assertIn('zh',ex.LANGUAGES);self.assertNotIn('hu',ex.LANGUAGES)
        for e in ex.EXAMS: self.assertEqual(validate_recipe(ex.template(e))['languages'],list(ex.LANGUAGES))
    def test_no_hungarian_recipe_widening(self):
        for e in hu.EXAMS:
            self.assertEqual(validate_recipe(hu.template(e)),hu.template(e))
            r=hu.template(e);r['languages'].append('en')
            with self.assertRaises(ValueError): validate_recipe(r)
    def test_three_series_total_78_inputs(self):
        self.assertEqual(sum(len(ex.template(e)['videos']) for e in ex.EXAMS),78)
        self.assertEqual(ex.EXAMS,('ielts','goethe-b2','toefl'))
    def test_single_foreign_trial_is_ielts_en(self):
        r=ex.template(trial=True);self.assertEqual(validate_recipe(r)['languages'],['en']);self.assertEqual(len(r['videos']),1)
        with self.assertRaises(ValueError): ex.template('toefl',True)
    def test_trial_on_series_recipe_rejected(self):
        with self.assertRaisesRegex(ValueError,'single_en_trial'):
            validate_command(command('trial',{'recipe_id':ex.recipe_id('toefl'),'version':'v1','preflight_event_id':str(uuid.uuid4())}))
    def test_start_on_trial_recipe_rejected(self):
        with self.assertRaises(ValueError): validate_command(command('start_series',{'recipe_id':ex.TRIAL_ID,'version':'v1','preflight_event_id':str(uuid.uuid4()),'approval':{}}))
    def test_audio_cannot_be_sped_up(self):
        r=ex.template(trial=True);r['videos'][0]['timeline']['audio_policy']['playback_rate']=1.01
        with self.assertRaises(ValueError): validate_recipe(r)
    def test_audio_cannot_be_trimmed(self):
        r=ex.template(trial=True);r['videos'][0]['timeline']['audio_policy']['trim']=True
        with self.assertRaises(ValueError): validate_recipe(r)
    def test_audio_cannot_be_regenerated(self):
        r=ex.template(trial=True);r['videos'][0]['timeline']['audio_policy']['regenerate']=True
        with self.assertRaises(ValueError): validate_recipe(r)
    def test_publication_not_authorized(self):
        r=ex.template(trial=True);r['videos'][0]['timeline']['owner_approval']['publish']=True
        with self.assertRaises(ValueError): validate_recipe(r)
    def test_black_outro_60_frames(self):
        for e in ex.EXAMS:
            for v in ex.template(e)['videos']:
                t=v['timeline'];self.assertEqual(t['outro']['end_frame']-t['outro']['black_start_frame'],60)
                self.assertGreaterEqual(t['outro']['black_start_frame']/30,t['audio_duration_seconds']+.9)
        r=ex.template(trial=True);r['videos'][0]['timeline']['outro']['black_start_frame']+=1
        with self.assertRaises(ValueError): validate_recipe(r)
    def test_scene_frames_single_source(self):
        for e in ex.EXAMS:
            for v in ex.template(e)['videos']:
                t=v['timeline'];offset=0
                for n,row in zip(t['sceneFrames'],t['timing']):
                    self.assertEqual(row,{'start_ms':round(offset*1000/30),'end_ms':round((offset+n)*1000/30)});offset+=n
    def test_arabic_rtl_only(self):
        for v in ex.template('ielts')['videos']: self.assertEqual(v['timeline']['direction'],'rtl' if v['language']=='ar' else 'ltr')
        r=ex.template('ielts');r['videos'][18]['timeline']['direction']='ltr'
        with self.assertRaises(ValueError): validate_recipe(r)
    def test_labels_match_exact_approved_with_limits(self):
        for e in ex.EXAMS:
            for v in ex.template(e)['videos']:
                for k,s in v['timeline']['texts']['labels'].items(): self.assertLessEqual(len(s),ex.APPROVED['label_limits']['exams'][e]['labels'][k]['max'])
        r=ex.template(trial=True);r['videos'][0]['timeline']['texts']['cta']='Próbáld ki ingyen 14 napig!'
        with self.assertRaises(ValueError): validate_recipe(r)
    def test_all_changes_reported_in_one_pass(self):
        r=ex.template(trial=True);r['files'][0]['sha256']='0'*64;r['videos'][0]['timeline']['texts']['slogan']='x'
        self.assertGreaterEqual(len(ex.diagnose(r)),2)
    def test_missing_inputs_report_all_three_keys(self):
        with tempfile.TemporaryDirectory() as d:
            r=ex.template(trial=True);row=preflight.input_check(d,r,r['videos'][0])
            self.assertEqual(len(row['errors']),3);self.assertEqual(set(row['skipped_checks']),{'audio','timeline','alignment'});self.assertFalse(row['ok'])
    def test_waveform_zero_start_no_speed_compensation(self):
        with self.assertRaises(ValueError): media.waveform_metrics([100,200,400],[0,100,200,400])
    def test_unknown_claims_rejected_in_all_exams(self):
        for exam,text in [('ielts','Band score'),('goethe-b2','Answer key: 3 mistakes'),('toefl','Pronunciation and fluency')]:
            v=ex.template(exam)['videos'][0];row={'records':[{'kind':'text','role':'task','text':text,'left':100,'right':500,'top':420,'bottom':460}]}
            self.assertIn('exi_unverified_claim_or_text',media.check_frame(row,0,v))
    def test_percentages_require_localized_practice_label(self):
        v=ex.template('toefl')['videos'][0];row={'records':[{'kind':'text','role':'task','text':'78%','left':130,'right':300,'top':665,'bottom':780}]}
        self.assertIn('exi_percentage_without_practice_label',media.check_frame(row,0,v))
    def test_each_frame_required(self):
        v=ex.template(trial=True)['videos'][0]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'layout';p.write_text('{}\n')
            with self.assertRaisesRegex(ValueError,'frames_missing'):media.verify_layout(p,v)
    def test_image_validator_copies_unchanged(self):
        for name in ('exam_situations_i18n.py','exam_situations_i18n_media.py','exam-situations-i18n-approved.json','contract.py','exam_situations.py','exam_situations_media.py','exam-situations-approved.json'):
            self.assertEqual((HERE/name).read_bytes(),(HERE/'exam-situations-i18n-renderer/validation'/name).read_bytes())
        root=HERE/'exam-situations-i18n-renderer'
        for line in (root/'SHA256SUMS').read_text().splitlines():
            expected,name=line.split('  ',1)
            self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(),expected,name)
    def test_missing_trial_preflight_id_rejected(self):
        with self.assertRaises(ValueError):
            validate_command(command('trial',{'recipe_id':ex.TRIAL_ID,'version':'v1'}))
    def test_missing_series_approval_rejected(self):
        with self.assertRaises(ValueError):
            validate_command(command('start_series',{'recipe_id':ex.recipe_id('ielts'),'version':'v1','preflight_event_id':str(uuid.uuid4())}))
    def test_digest_bound_refresh_does_not_replace_legacy(self):
        from agent import refresh_exam_i18n_renderer
        with tempfile.TemporaryDirectory() as d:
            config=Path(d)/'config';reviewed=Path(d)/'reviewed'
            binding={'image':'sha256:'+'a'*64,'reviewed':True,'scenes':ex.SCENES}
            config.write_text(json.dumps({'renderers':{ex.RENDERER:binding},'memory':'changed'}));reviewed.write_text(json.dumps({ex.RENDERER:binding}))
            live={'renderers':{'legacy':{'image':'kept'}},'memory':'4g'}
            refresh_exam_i18n_renderer(live,config,reviewed)
            self.assertEqual(live['memory'],'4g');self.assertEqual(live['renderers']['legacy'],{'image':'kept'});self.assertEqual(live['renderers'][ex.RENDERER],binding)
            live['renderers'][ex.RENDERER]={**binding,'image':'sha256:'+'b'*64}
            with self.assertRaisesRegex(ValueError,'immutable_renderer_conflict'):refresh_exam_i18n_renderer(live,config,reviewed)

class Gates(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.archive=Archive();self.state=State(Path(self.tmp.name)/'state',self.archive)
        for e in ex.EXAMS: self.state.apply(command('register_recipe',ex.template(e)))
        self.state.apply(command('register_recipe',ex.template(trial=True)))
        with self.state.transaction() as db:
            for e,jid in ex.HU_JOBS.items():
                r=hu.template(e);receipt={'object_key':hu.recipe_id(e)+'/v1/'+e+'-hu','sha256':'a'*64};self.archive.receipts.append(receipt)
                db.execute('INSERT INTO recipes VALUES(?,?,?,?)',(r['recipe_id'],'v1',digest(r),canonical(r).decode()))
                db.execute("INSERT INTO jobs(id,recipe,version,mode,status,trial_receipt) VALUES(?,?,?,'trial','completed',?)",(jid,r['recipe_id'],'v1',canonical(receipt).decode()))
            anchors=preflight.anchors(self.state,db)
        self.report={'ok':True,'contract_sha256':digest(ex.contract_export()),'recipe_hashes':{ex.recipe_id(e):digest(ex.template(e)) for e in ex.EXAMS},'hu_receipts':anchors,'image':'sha256:'+'a'*64}
        self.event=gates.record(self.state,self.report)
    def tearDown(self): self.tmp.cleanup()
    def trial(self):return command('trial',{'recipe_id':ex.TRIAL_ID,'version':'v1','preflight_event_id':self.event})
    def series(self,exam='ielts'):
        return command('start_series',{'recipe_id':ex.recipe_id(exam),'version':'v1','preflight_event_id':self.event,'approval':{'approval_id':str(uuid.uuid4()),'owner_authorized':True,'recipe_sha256':digest(ex.template(exam)),'trial_receipt_sha256':digest(self.en_receipt),'approved_at':int(time.time())}})
    def completed_trial(self):
        self.state.acknowledge(self.event);self.state.apply(self.trial());job=self.state.claim()
        self.en_receipt={'object_key':ex.TRIAL_ID+'/v1/ielts-en','sha256':'b'*64};self.archive.receipts.append(self.en_receipt)
        self.state.finish_video(job,self.en_receipt['object_key'],self.en_receipt)
    def test_ack_required_before_any_trial(self):
        with self.assertRaisesRegex(ValueError,'ack_required'): self.state.apply(self.trial())
    def test_failed_preflight_never_queues(self):
        event=gates.record(self.state,{**self.report,'ok':False});self.state.acknowledge(event);c=self.trial();c['payload']['preflight_event_id']=event
        with self.assertRaisesRegex(ValueError,'preflight_failed'):self.state.apply(c)
    def test_trial_claim_and_series_skip_english_once(self):
        self.completed_trial();result=self.state.apply(self.series());self.assertEqual(self.state.apply(self.series())['id'],result['id']);job=self.state.claim()
        self.assertEqual(job['cursor'],1);self.assertEqual(job['manifest']['videos'][job['cursor']]['language'],'de')
    def test_missing_archived_trial_blocks_series(self):
        self.completed_trial();self.archive.receipts.remove(self.en_receipt)
        with self.assertRaisesRegex(ValueError,'trial_archive_unverified'): self.state.apply(self.series())
    def test_owner_approval_receipt_binding(self):
        self.completed_trial();c=self.series();c['payload']['approval']['trial_receipt_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'owner_trial_approval_required'): self.state.apply(c)
    def test_order_ielts_goethe_toefl(self):
        self.completed_trial()
        with self.assertRaisesRegex(ValueError,'prior_exam'): self.state.apply(self.series('goethe-b2'))
    def test_single_active_job(self):
        self.completed_trial();self.state.apply(self.series());self.assertIsNotNone(self.state.claim());self.assertIsNone(self.state.claim())
    def test_failed_series_stops_siblings(self):
        self.completed_trial();self.state.apply(self.series());job=self.state.claim();self.state.fail(job,'render_failed')
        with self.state.transaction() as db:
            db.execute("INSERT INTO jobs(id,recipe,version,mode,status) VALUES(?,?,'v1','series','queued')",(str(uuid.uuid4()),ex.recipe_id('goethe-b2')))
        self.assertIsNone(self.state.claim())
    def test_host_errors_keep_registration_errors(self):
        with self.state.transaction() as db:db.execute('DELETE FROM recipes WHERE id=?',(ex.recipe_id('toefl'),))
        with patch.object(preflight,'input_check',return_value={'ok':True}),patch.object(preflight,'host_check',return_value={'image':None,'errors':[{'stage':'renderer','code':'exi_renderer_binding'}]}):
            result=preflight.run({'recipe_root':self.tmp.name},self.state)
        self.assertFalse(result['ok']);self.assertEqual(len(result['errors']),2)

if __name__=='__main__':unittest.main()
