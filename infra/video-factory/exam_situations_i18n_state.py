"""Durable ACK and archived-trial gates, isolated from old contracts and receipt semantics."""
import json
import time
import uuid
import exam_situations_i18n as ex
from contract import canonical,digest
from exam_situations_i18n_preflight import anchors,input_check


def tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS exam_i18n_checks(event_id TEXT PRIMARY KEY,report TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS exam_i18n_gates(job_id TEXT PRIMARY KEY,event_id TEXT NOT NULL,approval TEXT)')


def record(state,report):
    with state.transaction() as db:
        before=db.execute('SELECT COALESCE(MAX(rowid),0) FROM outbox').fetchone()[0]
        state.emit(db,'self_check',ex.CONTRACT_ID,report)
        row=db.execute('SELECT id FROM outbox WHERE rowid>? ORDER BY rowid DESC LIMIT 1',(before,)).fetchone()
        db.execute('INSERT INTO exam_i18n_checks VALUES(?,?)',(row['id'],canonical(report).decode()))
        return row['id']


def gate(state,db,event_id,image=None):
    row=db.execute('SELECT c.report,o.sent FROM exam_i18n_checks c JOIN outbox o ON o.id=c.event_id WHERE c.event_id=?',(event_id,)).fetchone()
    if not row or row['sent']!=1: raise ValueError('exi_preflight_ack_required')
    r=json.loads(row['report'])
    if r.get('ok') is not True or r.get('contract_sha256')!=digest(ex.contract_export()) or len(r.get('recipe_hashes',{}))!=3 or (image is not None and r.get('image')!=image): raise ValueError('exi_preflight_failed')
    for exam in ex.EXAMS:
        row=db.execute('SELECT hash FROM recipes WHERE id=? AND version=?',(ex.recipe_id(exam),'v1')).fetchone()
        if not row or row['hash']!=r['recipe_hashes'].get(ex.recipe_id(exam)) or row['hash']!=digest(ex.template(exam)): raise ValueError('exi_preflight_stale')
    if anchors(state,db)!=r.get('hu_receipts'): raise ValueError('exi_hu_anchor_changed')
    return r


def trial_receipt(state,db):
    row=db.execute("SELECT trial_receipt FROM jobs WHERE recipe=? AND version='v1' AND mode='trial' AND status='completed'",(ex.TRIAL_ID,)).fetchone()
    if not row or not row['trial_receipt']: raise ValueError('exi_verified_en_trial_required')
    r=json.loads(row['trial_receipt'])
    if r.get('object_key')!=ex.TRIAL_ID+'/v1/ielts-en' or state.archive is None or not state.archive.verify(r): raise ValueError('exi_trial_archive_unverified')
    return r


def approval_check(state,db,manifest,approval):
    if approval is None or approval['owner_authorized'] is not True or approval['recipe_sha256']!=digest(manifest) or approval['trial_receipt_sha256']!=digest(trial_receipt(state,db)): raise ValueError('exi_owner_trial_approval_required')
    if type(approval['approved_at']) is not int or not 0<approval['approved_at']<=int(time.time())+60: raise ValueError('exi_approval_time')


def start(state,db,p,mode):
    row=db.execute('SELECT manifest FROM recipes WHERE id=? AND version=?',(p['recipe_id'],p['version'])).fetchone()
    if not row: raise ValueError('recipe_not_registered')
    manifest=ex.validate(json.loads(row['manifest']));gate(state,db,p['preflight_event_id'])
    approval=p.get('approval');cursor=0
    if mode=='series':
        approval_check(state,db,manifest,approval)
        exam=manifest['videos'][0]['exam'];i=ex.EXAMS.index(exam)
        for previous in ex.EXAMS[:i]:
            if not db.execute("SELECT 1 FROM jobs WHERE recipe=? AND version='v1' AND mode='series' AND status='completed'",(ex.recipe_id(previous),)).fetchone(): raise ValueError('exi_prior_exam_required')
        # The English IELTS video is the verified trial, never generated a second time.
        cursor=1 if exam=='ielts' else 0
    else:
        if p['recipe_id']!=ex.TRIAL_ID: raise ValueError('exi_single_en_trial_only')
    db.execute('INSERT OR IGNORE INTO jobs(id,recipe,version,mode,status,cursor) VALUES(?,?,?,?,?,?)',(str(uuid.uuid4()),p['recipe_id'],'v1',mode,'queued',cursor))
    job=db.execute('SELECT id,status FROM jobs WHERE recipe=? AND version=? AND mode=?',(p['recipe_id'],'v1',mode)).fetchone()
    db.execute('INSERT OR IGNORE INTO exam_i18n_gates VALUES(?,?,?)',(job['id'],p['preflight_event_id'],canonical(approval).decode()))
    return dict(job)


def before_render(state,job,config):
    ex.validate(job['manifest'])
    with state.transaction() as db:
        row=db.execute('SELECT * FROM exam_i18n_gates WHERE job_id=?',(job['id'],)).fetchone()
        if not row: raise ValueError('exi_preflight_ack_required')
        gate(state,db,row['event_id'],config['renderers'][ex.RENDERER]['image'])
        if job['mode']=='series': approval_check(state,db,job['manifest'],json.loads(row['approval']))
    from storage import safe_path
    root=safe_path(config['recipe_root'],job['manifest']['recipe_id']+'/v1')
    result=input_check(root,job['manifest'],job['manifest']['videos'][job['cursor']])
    if not result['ok']: raise ValueError('exi_render_input_check_failed')
