import copy
import hashlib
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock, patch
import poster_topics as ex
import poster_topics_media as original
import poster_topics_text_fix_media as fixed
import poster_topics_text_fix as fix
import failure_report as fr
from agent import Runner
from state import State
from contract import digest


def row(v, s, frame):
    if s['visual'] == 'black-brand-outro':
        strings = ['kylo.study', v['brand_slogan']]
    elif s['visual'] == 'gold-dog-cta':
        strings = [s['display']]
    else:
        t = v['poster_texts']
        strings = [t['headline'], t['highlight'], s['display'], t['footer'], *(s['overlay'] or [])]
    records = [dict(kind='text',role='overlay' if i >= 4 else 'body',text=text,
        left=150,right=700,top=(1015+(i-4)*110 if i>=4 else 300+i*140),bottom=(1065+(i-4)*110 if i>=4 else 350+i*140),font_px=44,font_loaded=True)
        for i,text in enumerate(strings)]
    if s['visual'] == 'black-brand-outro':
        for r,role,box in zip(records,['domain','slogan'],[[150,850,780,130],[150,1010,780,110]]):
            r.update(brand_role=role,box=box,lines=1)
    if s['visual'] in ('black-brand-outro','gold-dog-cta'):
        records.append(dict(kind='image',role='dog',left=150,right=200,top=700,bottom=750))
    return dict(frame=frame,video_id=v['video_id'],language=v['language'],records=records)

class TextFix(unittest.TestCase):
    def test_actual_ar_and_ja_reproduce_and_correct(self):
        m=ex.template(ex.ORDER[8])
        for lang in ('ar','ja'):
            v=next(v for v in m['videos'] if v['language']==lang);s=v['scenes'][0];r=row(v,s,0)
            self.assertIn('pt_poster_text_mismatch',original.check_frame(r,0,v))
            self.assertEqual(fixed.check_frame(r,0,v),[])
            for f in range(s['frames']):self.assertEqual(fixed.check_frame(r,f,v),[])

    def test_exact_multiplicity_still_required(self):
        v=next(v for v in ex.template(ex.ORDER[8])['videos'] if v['language']=='ar');r=row(v,v['scenes'][0],0)
        for mutation in ('missing','extra','invented'):
            bad=copy.deepcopy(r)
            if mutation=='missing':bad['records'].pop(0)
            elif mutation=='extra':bad['records'].append(dict(bad['records'][0],top=1200,bottom=1240))
            else:bad['records'][0]['text']='Invented text'
            self.assertIn('pt_poster_text_mismatch',fixed.check_frame(bad,0,v))

    def test_all_260_videos_scene_checks_only_change_ar_ja_topic9(self):
        changed=set()
        for rid in ex.ORDER:
            for v in ex.template(rid)['videos']:
                for s in v['scenes']:
                    f=s['start_frame'];r=row(v,s,f)
                    self.assertEqual(fixed.check_frame(r,f,v),[],(v['video_id'],f))
                    if original.check_frame(r,f,v)!=fixed.check_frame(r,f,v):changed.add(v['video_id'])
        self.assertEqual(changed,{'poster-topics-20261214-v1-09-ar','poster-topics-20261214-v1-09-ja'})

    def test_overlay_scope_and_checksum(self):
        m=ex.template(ex.ORDER[8]);v=next(v for v in m['videos'] if v['language']=='ar')
        renderer=dict(reviewed=True,scenes=ex.SCENES,image=fix.REVIEWED_IMAGE_PREFIX+'a'*52)
        mounts=fix.validator_mounts(m,v,renderer)
        self.assertTrue(mounts[-1].endswith(':/app/validation/poster_topics_media.py:ro'))
        self.assertEqual(fix.validator_mounts(ex.template(ex.ORDER[0]),ex.template(ex.ORDER[0])['videos'][0],{}),[])
        with self.assertRaisesRegex(ValueError,'pt_text_fix_review_required'):fix.validator_mounts(m,v,dict(renderer,image='sha256:'+'f'*64))
        with tempfile.TemporaryDirectory() as tmp:
            for name in ['poster_topics_media.py','poster_topics_text_fix_media.py']:
                Path(tmp,name).write_bytes(Path(__file__).with_name(name).read_bytes())
            Path(tmp,'poster_topics_text_fix_media.py').write_text('changed')
            with self.assertRaisesRegex(ValueError,'pt_text_fix_checksum_failed'):fix.validator_mounts(m,v,renderer,tmp)

    def test_original_media_and_contract_immutable(self):
        self.assertEqual(hashlib.sha256(Path(original.__file__).read_bytes()).hexdigest(),fix.BASE_SHA256)
        self.assertEqual(hashlib.sha256(Path(fixed.__file__).read_bytes()).hexdigest(),fix.FIX_SHA256)
        self.assertEqual(hashlib.sha256(ex.CONTRACT_PATH.read_bytes()).hexdigest(),ex.CONTRACT_SHA256)

    def test_existing_archive_is_verified_not_rendered(self):
        m=ex.template(ex.ORDER[8]);job=dict(manifest=m,cursor=1,id='test');receipt={'sha256':'a'*64}
        runner=Runner.__new__(Runner);runner.config={};runner.state=Mock();runner.state.output.return_value=receipt
        runner.archive=Mock();runner.archive.verify.return_value=True
        with patch('agent.refresh_poster_topics_renderer'),patch('poster_topics_state.before_render'),patch('agent.subprocess.run') as docker:
            runner.render(job)
            docker.assert_not_called()
        runner.archive.verify.assert_called_once_with(receipt)
        runner.state.finish_video.assert_called_once_with(job,m['recipe_id']+'/v1/'+m['videos'][1]['video_id'],receipt)

    def test_retry_preserves_cursor_and_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=State(Path(tmp)/'state.sqlite3');jid=str(uuid.uuid4());m=ex.template(ex.ORDER[8])
            with state.transaction() as db:
                db.execute('INSERT INTO jobs(id,recipe,version,mode,status,cursor,attempts) VALUES(?,?,?,?,?,?,?)',(jid,m['recipe_id'],'v1','series','failed',1,1))
                db.execute('INSERT INTO outputs VALUES(?,?)',('old/video','{"sha256":"unchanged"}'))
            command=dict(schema_version=1,delivery_id=str(uuid.uuid4()),operation='retry',payload=dict(job_id=jid))
            result=state.apply(command)
            self.assertEqual((result['status'],result['cursor'],result['attempts']),('queued',1,1))
            self.assertEqual(state.output('old/video'),{'sha256':'unchanged'})
            self.assertEqual(state.apply(command),result)

    def test_both_deploy_paths_use_same_correction_inventory(self):
        root=Path(__file__).parent
        names=(root/'poster-text-fix-runtime.txt').read_text().splitlines()
        self.assertEqual(names,['poster_topics_text_fix.py','poster_topics_text_fix_media.py'])
        for script in ('install.sh','activate-manager.sh'):
            self.assertIn('done < "$SRC/poster-text-fix-runtime.txt"',(root/script).read_text())
        checks=dict(line.split(None,1)[::-1] for line in (root/'SHA256SUMS').read_text().splitlines())
        for name in names:
            self.assertEqual(checks[name],hashlib.sha256((root/name).read_bytes()).hexdigest())

    def test_failure_report_exposes_safe_precise_code(self):
        jid=str(uuid.uuid4());m=ex.template(ex.ORDER[8]);job=dict(id=jid,recipe=m['recipe_id'],version='v1',attempts=1,recipe_sha256=digest(m))
        stored=dict(at=1797118630,job_id=jid,recipe_id=m['recipe_id'],version='v1',attempt=1,cursor=1,code='render_or_verification_failed',detail=dict(stderr_tail='ValueError: pt_poster_text_mismatch',where=['agent.py:475 render']))
        self.assertEqual(fr.build(stored,job,'vps-1',[])['errors'][0]['detail_codes'],['pt_poster_text_mismatch'])

if __name__=='__main__':unittest.main()
