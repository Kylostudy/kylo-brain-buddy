import copy
import hashlib
import json
import shutil
import subprocess
import os
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock,patch
import poster_additions as addition
import poster_additions_runtime as runtime
import poster_additions_state as gates
import poster_additions_preflight as preflight
import poster_topics as old
from state import State
from contract import canonical,digest
from recipe_runtime import validate_command,validate_recipe
from test_poster_topics_text_fix import row
import poster_additions_media as media

ROOT=Path(__file__).parent
ZH=addition.SCOPES['kylo-poster-topics-20261214-zh-v2']
BATCH=addition.SCOPES['kylo-poster-topics-20261224-v2']
def command(op,p):return dict(schema_version=1,delivery_id=str(uuid.uuid4()),operation=op,payload=p)

def report(scope):
    export=scope.contract_export()
    return dict(contract_id=scope.CONTRACT_ID,ok=True,contract_sha256=scope.CONTRACT_SHA256,contract_export_sha256=digest(export),
        overlay_sha256=export['overlay_sha256'],image=runtime.REVIEWED_IMAGE,skipped_checks=[],input_ok=True,readback_ok=True,
        recipe_hashes={r:digest(scope.template(r)) for r in scope.ORDER},renderer_validation=[dict(contract_sha256=scope.CONTRACT_SHA256,
        validator_sha256=export['validator_sha256'],overlay_sha256=export['overlay_sha256'],recipe_sha256=digest(scope.template(r)),
        videos_validated=len(scope.template(r)['videos']),ok=True,image=runtime.REVIEWED_IMAGE,errors=[]) for r in scope.ORDER])

class Additions(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.archive=Mock();self.archive.verify.return_value=True
        self.state=State(Path(self.tmp.name)/'state.db',archive=self.archive)
    def tearDown(self):self.tmp.cleanup()
    def setup_scope(self,scope,ack=True,trial=True):
        for rid in scope.ORDER:self.state.apply(command('register_recipe',scope.template(rid)))
        event=gates.record(self.state,report(scope))
        with self.state.transaction() as db:
            if ack:db.execute('UPDATE outbox SET sent=1 WHERE id=?',(event,))
            if trial:
                db.execute('INSERT INTO jobs(id,recipe,version,mode,status,trial_receipt) VALUES(?,?,?,?,?,?)',
                    (str(uuid.uuid4()),scope.TRIAL['recipe_id'],scope.TRIAL['version'],'trial','completed','{"sha256":"archived-trial"}'))
        return event
    def series(self,scope,event,rid=None):
        rid=rid or scope.ORDER[0]
        return command('start_series',dict(recipe_id=rid,version='v2',preflight_event_id=event,approval=dict(approval_id=str(uuid.uuid4()),
            recipe_sha256=digest(scope.template(rid)),trial_receipt_sha256=digest({'sha256':'archived-trial'}),approved_at=int(time.time()),owner_authorized=True)))

    def test_scope_280_exact_requests_and_no_id_collisions(self):
        ids=set()
        for scope,count in [(ZH,10),(BATCH,270)]:
            videos=[v for r in scope.ORDER for v in scope.template(r)['videos']];self.assertEqual(len(videos),count)
            for rid in scope.ORDER:
                m=scope.template(rid);self.assertEqual(validate_recipe(m),m)
                for v in m['videos']:scope.validate_request(dict(manifest=m,video=v));ids.add(v['video_id'])
        self.assertEqual(len(ids),280)
        self.assertTrue(ids.isdisjoint({v['video_id'] for r in old.ORDER for v in old.template(r)['videos']}))
        self.assertEqual(BATCH.LANGUAGES,tuple(sorted(set(BATCH.LANGUAGES))))
        self.assertEqual(len(BATCH.LANGUAGES),27);self.assertEqual(ZH.LANGUAGES,('zh',))

    def test_old_contract_and_sources_unchanged(self):
        for name,h in runtime.LEGACY_PINS.items():self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),h)
        for name in ('poster_topics.py','poster_topics_media.py','poster-topics-v1-contract.json'):
            self.assertEqual((ROOT/name).read_bytes(),(ROOT/'poster-topics-renderer/validation'/name).read_bytes())
        self.assertEqual(len(old.RECIPES),10);self.assertNotIn('zh',old.LANGUAGES)

    def test_four_exam_rules_and_non_exam_overlay_rejection(self):
        for rid in BATCH.ORDER:
            m=BATCH.template(rid)
            for v in m['videos']:
                self.assertEqual(bool(v['exam']),any(s['overlay'] for s in v['scenes']))
            v=copy.deepcopy(m['videos'][0])
            if v['exam']:
                v['opening_exam_name_end_seconds']=3.001;self.assertIn('pt_opening_name_after_3s',{e['code'] for e in BATCH.video_errors(v)})
                v=copy.deepcopy(m['videos'][0]);next(s for s in reversed(v['scenes']) if s['visual']=='exam-poster')['frames']=149
                self.assertIn('pt_feedback_overlay',{e['code'] for e in BATCH.video_errors(v)})
            else:
                v['scenes'][0]['overlay']=['x','y'];self.assertIn('pt_overlay_not_allowed',{e['code'] for e in BATCH.video_errors(v)})

    def test_unknown_versions_modified_or_cross_family_rejected(self):
        for scope in (ZH,BATCH):
            m=scope.template(scope.ORDER[0])
            for key,value in [('version','v1'),('renderer','other'),('publish',True)]:
                bad=copy.deepcopy(m);bad[key]=value
                with self.assertRaises(ValueError):validate_recipe(bad)
            bad=copy.deepcopy(m);bad['videos'][0]['fps']=True
            with self.assertRaises(ValueError):scope.validate_request(dict(manifest=m,video=bad['videos'][0]))
        with self.assertRaises(ValueError):ZH.validate(BATCH.template(BATCH.ORDER[0]))

    def test_number_normalization_preserves_exact_recipe(self):
        m=BATCH.template(BATCH.ORDER[0]);c=command('register_recipe',json.loads(json.dumps(m).replace('.0,',',')))
        validate_command(c);self.assertEqual(digest(c['payload']),digest(m))

    def test_no_chinese_trial_and_only_batch_hu_toefl_trial(self):
        with self.assertRaisesRegex(ValueError,'no_new_trial'):ZH.validate_command(command('trial',{}))
        p=dict(recipe_id=BATCH.TRIAL['recipe_id'],version='v2',video_id=BATCH.TRIAL['video_id'],preflight_event_id=str(uuid.uuid4()))
        validate_command(command('trial',p))
        for changed in [dict(video_id=p['video_id'].replace('-hu','-zh')),dict(recipe_id=BATCH.ORDER[1])]:
            with self.assertRaises(ValueError):validate_command(command('trial',dict(p,**changed)))

    def test_unacked_and_cross_scope_preflight_cannot_start(self):
        event=self.setup_scope(BATCH,ack=False)
        with self.assertRaisesRegex(ValueError,'ack_required'):self.state.apply(self.series(BATCH,event))
        with self.state.transaction() as db:db.execute('UPDATE outbox SET sent=1 WHERE id=?',(event,))
        with self.state.transaction() as db:
            with self.assertRaisesRegex(ValueError,'ack_required'):gates.gate(self.state,db,ZH,event)

    def test_stale_overlay_and_image_evidence_rejected(self):
        event=self.setup_scope(BATCH)
        for key,value in [('overlay_sha256','0'*64),('image','sha256:'+'0'*64),('input_ok',False),('skipped_checks',['glyphs'])]:
            r=report(BATCH);r[key]=value
            with self.state.transaction() as db:db.execute('UPDATE poster_additions_checks SET report=? WHERE event_id=?',(canonical(r).decode(),event))
            with self.assertRaisesRegex(ValueError,'preflight_failed'):self.state.apply(self.series(BATCH,event))
        r=report(BATCH);r['renderer_validation'][0]['recipe_sha256']='0'*64
        with self.state.transaction() as db:db.execute('UPDATE poster_additions_checks SET report=? WHERE event_id=?',(canonical(r).decode(),event))
        with self.assertRaisesRegex(ValueError,'preflight_failed'):self.state.apply(self.series(BATCH,event))

    def test_chinese_reuses_old_trial_and_batch_requires_own(self):
        event=self.setup_scope(ZH)
        result=self.state.apply(self.series(ZH,event))
        with self.state.transaction() as db:
            j=db.execute('SELECT * FROM jobs WHERE id=?',(result['id'],)).fetchone();self.assertEqual(j['cursor'],0)
        event=self.setup_scope(BATCH,trial=False)
        with self.assertRaisesRegex(ValueError,'verified_hu_trial_required'):self.state.apply(self.series(BATCH,event))

    def test_batch_trial_skip_and_prior_topic_order(self):
        event=self.setup_scope(BATCH)
        j=self.state.apply(self.series(BATCH,event))
        with self.state.transaction() as db:self.assertEqual(db.execute('SELECT cursor FROM jobs WHERE id=?',(j['id'],)).fetchone()[0],1)
        with self.assertRaisesRegex(ValueError,'prior_topic_required'):self.state.apply(self.series(BATCH,event,BATCH.ORDER[1]))

    def test_retry_preserves_cursor_outputs_and_gates(self):
        event=self.setup_scope(BATCH);result=self.state.apply(self.series(BATCH,event));jid=result['id']
        with self.state.transaction() as db:
            db.execute("UPDATE jobs SET status='failed',cursor=8,attempts=1 WHERE id=?",(jid,));db.execute('INSERT INTO outputs VALUES(?,?)',('old/video','{"sha256":"unchanged"}'))
        c=command('retry',dict(job_id=jid));r=self.state.apply(c)
        self.assertEqual((r['cursor'],r['attempts'],r['status']),(8,1,'queued'));self.assertEqual(self.state.apply(c),r)
        self.assertEqual(self.state.output('old/video'),{'sha256':'unchanged'})
        with self.state.transaction() as db:self.assertEqual(db.execute('SELECT event_id FROM poster_additions_gates WHERE job_id=?',(jid,)).fetchone()[0],event)

    def test_full_image_and_pinned_overlay_mounts(self):
        m=ZH.template(ZH.ORDER[0]);renderer=dict(image=runtime.REVIEWED_IMAGE,reviewed=True,scenes=ZH.SCENES)
        mounts=runtime.validator_mounts(m,renderer,m['videos'][0]);self.assertTrue(all(x.endswith(':ro') for x in mounts[1::2]))
        self.assertTrue(any('/legacy/poster_topics.py:ro' in x for x in mounts));self.assertTrue(any('/poster-topics-v1-contract.json:ro' in x for x in mounts))
        with self.assertRaisesRegex(ValueError,'review_required'):runtime.validator_mounts(m,dict(renderer,image=runtime.REVIEWED_IMAGE[:-1]+'0'))
        with tempfile.TemporaryDirectory() as tmp:
            for name in set(runtime.PINS)|set(runtime.LEGACY_PINS)|{'poster_additions_runtime.py'}:shutil.copyfile(ROOT/name,Path(tmp)/name)
            Path(tmp,'poster_additions.py').write_text('changed')
            with self.assertRaisesRegex(ValueError,'overlay_checksum'):runtime.validator_mounts(m,renderer,root=tmp)

    def test_preflight_executes_same_overlay_and_never_renders(self):
        m=BATCH.template(BATCH.ORDER[0]);e=BATCH.contract_export();response=dict(e,recipe_sha256=digest(m),videos_validated=len(m['videos']),errors=[],ok=True)
        with patch('poster_additions_preflight.subprocess.run',return_value=Mock(stdout=json.dumps(response).encode())) as call:
            rows,errors=preflight.renderer_validation(BATCH,runtime.REVIEWED_IMAGE,[m])
        self.assertEqual(errors,[]);self.assertEqual(len(rows),1)
        cmd=call.call_args.args[0];self.assertIn('--entrypoint',cmd);self.assertIn('python3',cmd)
        self.assertEqual(cmd[cmd.index(runtime.REVIEWED_IMAGE)-1],runtime.validator_mounts(m,dict(image=runtime.REVIEWED_IMAGE,reviewed=True,scenes=BATCH.SCENES))[-1])

    def test_container_overlay_imports_and_hashes_match_host(self):
        for scope in (ZH,BATCH):
            with tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp)
                manifest=scope.template(scope.ORDER[0])
                mounts=runtime.validator_mounts(manifest,dict(image=runtime.REVIEWED_IMAGE,reviewed=True,scenes=scope.SCENES))
                for binding in mounts[1::2]:
                    src,dst,_=binding.split(':')
                    relative=dst.removeprefix('/app/validation/')
                    target=base/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target)
                shutil.copyfile(ROOT/'contract.py',base/'contract.py')
                code="import json,poster_topics as ex; m=ex.template(ex.ORDER[0]); [ex.validate_request({'manifest':m,'video':v}) for v in m['videos']]; print(json.dumps(ex.contract_export()))"
                got=json.loads(subprocess.check_output(['python3','-c',code],cwd=base,env=dict(os.environ,PYTHONPATH=str(base))))
                self.assertEqual(got,scope.contract_export())

    def test_recovered_archive_never_renders_again(self):
        from agent import Runner
        m=BATCH.template(BATCH.ORDER[0]);job=dict(manifest=m,cursor=2,id='existing');receipt={'sha256':'unchanged'}
        runner=Runner.__new__(Runner);runner.config={};runner.state=Mock();runner.state.output.return_value=receipt
        runner.archive=Mock();runner.archive.verify.return_value=True
        with patch('agent.subprocess.run') as docker:
            runner.render(job);docker.assert_not_called()
        runner.archive.verify.assert_called_once_with(receipt)
        runner.state.finish_video.assert_called_once_with(job,m['recipe_id']+'/v2/'+m['videos'][2]['video_id'],receipt)

    def test_deploy_inventory_is_shared_and_complete(self):
        names=(ROOT/'poster-additions-runtime.txt').read_text().splitlines()
        self.assertEqual(len(names),9)
        for script in ('install.sh','activate-manager.sh'):
            self.assertIn('done < "$SRC/poster-additions-runtime.txt"',(ROOT/script).read_text())
        sums=dict(line.split(None,1)[::-1] for line in (ROOT/'SHA256SUMS').read_text().splitlines())
        for name in names:
            self.assertEqual(sums[name],hashlib.sha256((ROOT/name).read_bytes()).hexdigest())

    def test_exact_text_counts_and_exam_name_at_every_scene(self):
        for scope in (ZH,BATCH):
            for rid in scope.ORDER:
                for v in scope.template(rid)['videos']:
                    for s in v['scenes']:
                        f=s['start_frame'];r=row(v,s,f);self.assertEqual(media.check_frame(r,f,v),[],(v['video_id'],f))
                        bad=copy.deepcopy(r);bad['records'][0]['text']='Invented'
                        self.assertTrue(media.check_frame(bad,f,v))

if __name__=='__main__':unittest.main()


def test_zh_v3_durations_match_kylogic_decoded_samples():
    import json
    zh3 = addition.SCOPES['kylo-poster-topics-20261214-zh-v3']
    assert zh3.VERSION == 'v3' and zh3.is_zh and len(zh3.ORDER) == 10
    report = {(s['video_id'], s['audio']): s['package_seconds'] for s in json.loads(
        (Path(__file__).parent / 'testdata' / 'zh-v2-duration-report.json').read_text())['scenes']}
    seen = 0
    for rid in zh3.ORDER:
        recipe = zh3.template(rid)
        assert zh3.diagnose(recipe) == []
        for v in recipe['videos']:
            for s in v['scenes']:
                assert abs(s['audio_duration_seconds'] - report[(v['video_id'], s['audio'])]) <= .000001
                seen += 1
    assert seen == len(report) == 44


def test_install_allowlist_accepts_every_inventory_entry():
    import re
    names=(ROOT/'poster-additions-runtime.txt').read_text().splitlines()
    for script in ('install.sh','activate-manager.sh'):
        text=(ROOT/script).read_text()
        pattern=re.search(r'\[\[ "\$file" =~ (\^poster_additions\S+) \]\]',text).group(1)
        for name in names:
            assert re.fullmatch(pattern,name), (script,name)
