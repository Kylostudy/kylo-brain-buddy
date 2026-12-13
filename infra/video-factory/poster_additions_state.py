"""Durable contract-namespaced ACKs; separate trial anchors, no automatic production."""
import json
import time
import uuid
from contract import canonical,digest
from poster_additions import scope_for


def tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS poster_additions_checks(event_id TEXT PRIMARY KEY,contract_id TEXT NOT NULL,report TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS poster_additions_gates(job_id TEXT PRIMARY KEY,contract_id TEXT NOT NULL,event_id TEXT NOT NULL,approval TEXT)')


def record(state,report):
    with state.transaction() as db:
        before=db.execute('SELECT COALESCE(MAX(rowid),0) FROM outbox').fetchone()[0]
        state.emit(db,'self_check',report['contract_id'],report)
        event=db.execute('SELECT id FROM outbox WHERE rowid>? ORDER BY rowid DESC LIMIT 1',(before,)).fetchone()['id']
        db.execute('INSERT INTO poster_additions_checks VALUES(?,?,?)',(event,report['contract_id'],canonical(report).decode()))
        return event


def gate(state,db,scope,event,image=None):
    row=db.execute('SELECT c.report,o.sent FROM poster_additions_checks c JOIN outbox o ON o.id=c.event_id WHERE c.event_id=? AND c.contract_id=?',(event,scope.CONTRACT_ID)).fetchone()
    if not row or row['sent']!=1:
        raise ValueError('pt_preflight_ack_required')
    r=json.loads(row['report']);export=scope.contract_export();e=r.get('renderer_validation',[])
    if (r.get('ok') is not True or r.get('contract_id')!=scope.CONTRACT_ID or r.get('contract_sha256')!=scope.CONTRACT_SHA256
            or r.get('contract_export_sha256')!=digest(export) or r.get('overlay_sha256')!=export['overlay_sha256']
            or r.get('image')!=export['image'] or (image is not None and r.get('image')!=image)
            or r.get('skipped_checks')!=[] or r.get('errors',[])!=[] or len(e)!=len(scope.ORDER)
            or set(r.get('recipe_hashes',{}))!=set(scope.ORDER)
            or r.get('input_ok') is not True or r.get('readback_ok') is not True):
        raise ValueError('pt_preflight_failed')
    for rid,proof in zip(scope.ORDER,e):
        rec=db.execute('SELECT hash FROM recipes WHERE id=? AND version=?',(rid,scope.VERSION)).fetchone()
        expected=digest(scope.template(rid))
        if not rec or rec['hash']!=expected or r.get('recipe_hashes',{}).get(rid)!=expected:
            raise ValueError('pt_preflight_stale')
        if (proof.get('ok') is not True or proof.get('errors')!=[] or proof.get('image')!=export['image']
                or proof.get('contract_sha256')!=scope.CONTRACT_SHA256 or proof.get('validator_sha256')!=export['validator_sha256']
                or proof.get('overlay_sha256')!=export['overlay_sha256'] or proof.get('recipe_sha256')!=expected
                or proof.get('videos_validated')!=len(scope.template(rid)['videos'])):
            raise ValueError('pt_preflight_failed')
    return r


def trial_receipt(state,db,scope):
    trial=scope.TRIAL
    row=db.execute("SELECT trial_receipt FROM jobs WHERE recipe=? AND version=? AND mode='trial' AND status='completed'",(trial['recipe_id'],trial['version'])).fetchone()
    if not row or not row['trial_receipt']:
        raise ValueError('pt_verified_hu_trial_required')
    receipt=json.loads(row['trial_receipt'])
    if state.archive is None or not state.archive.verify(receipt):
        raise ValueError('pt_trial_archive_unverified')
    return receipt


def approval_check(state,db,scope,manifest,approval):
    if (not isinstance(approval,dict) or approval.get('owner_authorized') is not True
            or approval.get('recipe_sha256')!=digest(manifest)
            or approval.get('trial_receipt_sha256')!=digest(trial_receipt(state,db,scope))):
        raise ValueError('pt_owner_trial_approval_required')
    if type(approval.get('approved_at')) is not int or not 0<approval['approved_at']<=int(time.time())+60:
        raise ValueError('pt_approval_time')


def start(state,db,p,mode):
    scope=scope_for(p)
    if mode not in ('trial','series'):
        raise ValueError('pt_mode_invalid')
    row=db.execute('SELECT manifest FROM recipes WHERE id=? AND version=?',(p['recipe_id'],scope.VERSION)).fetchone()
    if not row:
        raise ValueError('recipe_not_registered')
    manifest=scope.validate(json.loads(row['manifest']))
    gate(state,db,scope,p['preflight_event_id'])
    approval=p.get('approval')
    if mode=='trial':
        if scope.is_zh or (p['recipe_id'],p.get('video_id'))!=(scope.TRIAL['recipe_id'],scope.TRIAL['video_id']):
            raise ValueError('pt_single_hu_trial_only')
        cursor=[v['video_id'] for v in manifest['videos']].index(scope.TRIAL['video_id'])
    else:
        approval_check(state,db,scope,manifest,approval)
        for previous in scope.ORDER[:scope.ORDER.index(p['recipe_id'])]:
            if not db.execute("SELECT 1 FROM jobs WHERE recipe=? AND version=? AND mode='series' AND status='completed'",(previous,scope.VERSION)).fetchone():
                raise ValueError('pt_prior_topic_required')
        cursor=1 if manifest['videos'][0]['video_id']==scope.TRIAL['video_id'] else 0
    db.execute('INSERT OR IGNORE INTO jobs(id,recipe,version,mode,status,cursor) VALUES(?,?,?,?,?,?)',(str(uuid.uuid4()),p['recipe_id'],scope.VERSION,mode,'queued',cursor))
    job=db.execute('SELECT id,status FROM jobs WHERE recipe=? AND version=? AND mode=?',(p['recipe_id'],scope.VERSION,mode)).fetchone()
    old=db.execute('SELECT * FROM poster_additions_gates WHERE job_id=?',(job['id'],)).fetchone()
    if old and (old['contract_id']!=scope.CONTRACT_ID or old['event_id']!=p['preflight_event_id'] or old['approval']!=canonical(approval).decode()):
        raise ValueError('pt_addition_gate_conflict')
    db.execute('INSERT OR IGNORE INTO poster_additions_gates VALUES(?,?,?,?)',(job['id'],scope.CONTRACT_ID,p['preflight_event_id'],canonical(approval).decode()))
    return dict(job)


def before_render(state,job,config):
    scope=scope_for(job['manifest']);manifest=scope.validate(job['manifest']);video=manifest['videos'][job['cursor']]
    if job['mode']=='trial' and (scope.is_zh or video['video_id']!=scope.TRIAL['video_id']):
        raise ValueError('pt_single_hu_trial_only')
    if job['mode']=='series' and video['video_id']==scope.TRIAL['video_id']:
        raise ValueError('pt_trial_not_rendered_again')
    with state.transaction() as db:
        row=db.execute('SELECT * FROM poster_additions_gates WHERE job_id=? AND contract_id=?',(job['id'],scope.CONTRACT_ID)).fetchone()
        if not row:
            raise ValueError('pt_preflight_ack_required')
        gate(state,db,scope,row['event_id'],config['renderers'][scope.RENDERER]['image'])
        if job['mode']=='series':
            approval_check(state,db,scope,manifest,json.loads(row['approval']))
    from storage import safe_path
    from poster_topics_preflight import input_check
    from poster_additions_runtime import validator_mounts
    validator_mounts(manifest,config['renderers'][scope.RENDERER],video)
    root=safe_path(config['recipe_root'],manifest['recipe_id']+'/'+scope.VERSION)
    if not input_check(root,manifest,video)['ok']:
        raise ValueError('pt_render_input_check_failed')
