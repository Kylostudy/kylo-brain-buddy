"""One read-only 78-input report. Never registers, claims, renders or generates narration."""
import datetime
import json
import math
import shutil
import subprocess
from pathlib import Path
import exam_situations_i18n as ex
from exam_situations_media import duration
from contract import digest
from storage import safe_path,checksum


def detail(error):
    # Only a local fixed reason or exception type; never raw response or private content.
    s=str(error)
    return s if isinstance(error,ValueError) and s.startswith('exi_') and s.replace('_','').isalnum() else type(error).__name__


def anchor(state,db,exam):
    jid=ex.HU_JOBS[exam]
    row=db.execute("SELECT j.*,r.manifest FROM jobs j JOIN recipes r ON r.id=j.recipe AND r.version=j.version WHERE j.id=? AND j.mode='trial' AND j.status='completed'",(jid,)).fetchone()
    if not row or not row['trial_receipt']: raise ValueError('exi_hu_receipt_missing')
    manifest=json.loads(row['manifest']);receipt=json.loads(row['trial_receipt'])
    import exam_situations as hu
    hu.validate(manifest)
    if manifest['recipe_id']!=hu.recipe_id(exam) or receipt.get('object_key')!=hu.recipe_id(exam)+'/v1/'+exam+'-hu' or state.archive is None or not state.archive.verify(receipt): raise ValueError('exi_hu_archive_unverified')
    return digest(receipt)


def anchors(state,db):
    return {exam:anchor(state,db,exam) for exam in ex.EXAMS}


def input_check(root,manifest,video):
    t=video['timeline'];errors=[];checked=[]
    for key in video['audio'].values():
        stage='input_checksum'
        try:
            f=next(f for f in manifest['files'] if f['key']==key);p=safe_path(root,key)
            if not p.is_file() or p.stat().st_size!=f['bytes'] or checksum(p)!=f['sha256']: raise ValueError('exi_input_checksum')
            checked.append(key)
        except (ValueError,OSError) as e: errors.append({'stage':stage,'key':key,'code':detail(e)})
    measure=None
    for stage,key in [('timeline',video['audio']['timeline']),('audio',video['audio']['vo']),('alignment',video['audio']['alignment'])]:
        if key not in checked: continue
        try:
            p=safe_path(root,key)
            if stage=='timeline':
                if json.loads(p.read_text())!=t: raise ValueError('exi_timeline_mismatch')
            elif stage=='audio':
                measure=duration(p)
                if abs(measure['seconds']-t['audio_duration_seconds'])>.002: raise ValueError('exi_audio_duration')
            else:
                a=json.loads(p.read_text());required={'characters','character_start_times_seconds','character_end_times_seconds'}
                if set(a)!=required: raise ValueError('exi_alignment_invalid')
                chars,starts,ends=(a[k] for k in ('characters','character_start_times_seconds','character_end_times_seconds'))
                if not all(isinstance(x,list) for x in (chars,starts,ends)) or not 0<len(chars)==len(starts)==len(ends)<=50000: raise ValueError('exi_alignment_invalid')
                for c,s,e in zip(chars,starts,ends):
                    if not isinstance(c,str) or not c or any(type(n) not in (int,float) or not math.isfinite(n) for n in (s,e)) or not 0<=s<=e<=t['audio_duration_seconds']+.002: raise ValueError('exi_alignment_invalid')
                if any(s>e for s,e in zip(starts,starts[1:])): raise ValueError('exi_alignment_invalid')
            checked.append(stage)
        except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as e: errors.append({'stage':stage,'key':key,'code':detail(e)})
    return {'exam':video['exam'],'language':video['language'],'checked':checked,'errors':errors,'audio_measurement':measure,'ok':not errors,'skipped_checks':[s for s in ('timeline','audio','alignment') if s not in checked]}


def host_check(config,manifests):
    stage='renderer_binding'
    try:
        r=config['renderers'][ex.RENDERER];reviewed=json.loads(Path('/etc/kylo-video-factory/reviewed-renderers.json').read_text())
        if r!=reviewed.get(ex.RENDERER) or r.get('reviewed') is not True or r.get('scenes')!=ex.SCENES: raise ValueError('exi_renderer_binding')
        import re
        if not re.fullmatch(r'sha256:[a-f0-9]{64}',r.get('image','')): raise ValueError('exi_renderer_digest')
        stage='renderer_digest'
        if subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',r['image']],text=True,timeout=30).strip()!=r['image']: raise ValueError('exi_renderer_digest')
        stage='shared_fonts_and_glyphs'
        texts=[s for m in manifests for v in m['videos'] for s in [*v['timeline']['texts']['labels'].values(),*[v['timeline']['texts'][k] for k in ('cta','slogan','domain','practice_label')],*[s['text'] for s in v['timeline']['subtitles']]]]
        code='''import json,subprocess,sys
p=subprocess.run(['dpkg-query','-W','-f=${Status}\\n','fonts-noto-core','fonts-noto-cjk'],capture_output=True,text=True)
assert p.returncode==0 and p.stdout.splitlines()==['install ok installed']*2
covered=set()
for token in subprocess.check_output(['fc-list','--format','%{charset}\\n'],text=True).split():
 pair=token.split('-');covered.update(range(int(pair[0],16),int(pair[-1],16)+1))
assert all(ord(c) in covered for s in json.load(sys.stdin) for c in s if not c.isspace())
'''
        subprocess.run(['docker','run','--rm','-i','--pull','never','--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--user','65532:65532','--entrypoint','python3',r['image'],'-c',code],input=json.dumps(texts).encode(),capture_output=True,check=True,timeout=90)
        stage='disk_space'
        for k in ('work_root','archive_root'):
            u=shutil.disk_usage(config[k])
            if u.free<config['min_free_bytes'] or u.used/u.total>config['max_disk_fraction']: raise ValueError('exi_low_disk')
        stage='legacy_self_check'
        from universal_runtime import self_check
        legacy=self_check(config)
        if legacy.get('ok') is not True: raise ValueError('exi_legacy_self_check')
        return {'image':r['image'],'legacy_self_check':legacy,'errors':[]}
    except (ValueError,KeyError,OSError,subprocess.SubprocessError) as e: return {'image':None,'errors':[{'stage':stage,'code':detail(e)}]}


def run(config,state):
    report={'contract_id':ex.CONTRACT_ID,'contract_sha256':digest(ex.contract_export()),'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'recipe_hashes':{},'hu_receipts':{},'videos':[],'errors':[],'render_started':False,'tts_calls':0,'production_QA_pending':True}
    manifests=[]
    with state.transaction() as db:
        for exam in ex.EXAMS:
            row=db.execute('SELECT * FROM recipes WHERE id=? AND version=?',(ex.recipe_id(exam),'v1')).fetchone()
            if not row: report['errors'].append({'exam':exam,'stage':'registration','code':'exi_recipe_missing'});continue
            try:
                m=ex.validate(json.loads(row['manifest']))
                if digest(m)!=row['hash']: raise ValueError('exi_recipe_hash')
                manifests.append(m);report['recipe_hashes'][m['recipe_id']]=row['hash']
            except (ValueError,KeyError) as e: report['errors'].append({'exam':exam,'stage':'registration','code':detail(e)})
        for exam in ex.EXAMS:
            try: report['hu_receipts'][exam]=anchor(state,db,exam)
            except (ValueError,OSError,KeyError) as e: report['errors'].append({'exam':exam,'stage':'hu_anchor','code':detail(e)})
    for m in manifests:
        root=safe_path(config['recipe_root'],m['recipe_id']+'/v1')
        report['videos'] += [input_check(root,m,v) for v in m['videos']]
    host=host_check(config,manifests)
    report['errors'] += host.pop('errors')
    report.update(host)
    # Keep registration/anchor errors as well as host errors (never overwrite diagnostics).
    report['input_ok']=len(report['videos'])==78 and all(v['ok'] for v in report['videos'])
    report['ok']=report['input_ok'] and len(report['recipe_hashes'])==3 and len(report['hu_receipts'])==3 and not report['errors'] and report['image'] is not None
    return report
