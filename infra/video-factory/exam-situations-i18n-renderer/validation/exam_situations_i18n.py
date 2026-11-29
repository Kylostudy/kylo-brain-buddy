"""Additive exact-data 26-language contract. HU trials and their approvals stay immutable."""
import copy
import hashlib
import json
import uuid
from pathlib import Path
from contract import canonical, digest, keys, MAX_MANIFEST_BYTES, MAX_PACKAGE_BYTES

RENDERER = 'exam-situations-i18n-v1'
CONTRACT_ID = 'kylo-exam-situations-i18n-v1'
EXAMS = ('ielts', 'goethe-b2', 'toefl')
LANGUAGES = tuple('en de nl fr ja es pt it ko pl no sv cs tr sk sl da fi ar hi sr ru ro hr el zh'.split())
SCENES = ['exam-situation-%s-i18n-v1' % e for e in EXAMS]
APPROVED_PATH = Path(__file__).with_name('exam-situations-i18n-approved.json')
APPROVED = json.loads(APPROVED_PATH.read_text())
TRIAL_ID = 'exam-situations-ielts-en-trial'
SAFE = {'left':65,'right':950,'top':231,'bottom':1459}
TITLE_REGION = {'left':65,'right':950,'top':231,'bottom':395}
HU_JOBS = {'ielts':'0a85e725-01e8-4933-b98a-6ca401a9f39e', 'goethe-b2':'240e6720-f02e-45f6-b47a-cf6d05a99664','toefl':'3e2a79a5-7236-43bd-9eb5-df75c5a45990'}
AUDIO_POLICY = {'playback_rate':1,'start_ms':0,'trim':False,'regenerate':False,'speed_filters':[]}


def recipe_id(exam): return 'exam-situations-%s-i18n-series' % exam


def targeted(raw):
    return isinstance(raw, dict) and (raw.get('renderer') == RENDERER or raw.get('recipe_id') in {TRIAL_ID, *[recipe_id(e) for e in EXAMS]})


def template(exam='ielts', trial=False):
    if exam not in EXAMS or (trial and exam != 'ielts'): raise ValueError('exi_unknown_recipe')
    languages = ['en'] if trial else list(LANGUAGES)
    specs = [APPROVED['exams'][exam][l] for l in languages]
    return copy.deepcopy({'schema_version':1,'recipe_id':TRIAL_ID if trial else recipe_id(exam),'version':'v1',
        'renderer':RENDERER,'series':'other','languages':languages,'files':[f for s in specs for f in s['files']],
        'videos':[{'video_id':exam+'-'+l,'language':l,'exam':exam,'scene':'exam-situation-%s-i18n-v1'%exam,
            'width':1080,'height':1920,'duration_ms':s['timeline']['duration_ms'],'timeline':s['timeline'],
            'audio':{'vo':'audio/'+l+'/narration-mp3','alignment':'timing/'+l+'/alignment-json','timeline':'timing/'+l+'/timeline-json'}}
            for l,s in zip(languages,specs)]})


def diagnose(raw):
    from exam_situations import _differences
    if not isinstance(raw,dict): return [{'field':'manifest','code':'exi_object_required'}]
    trial = raw.get('recipe_id') == TRIAL_ID
    exam = 'ielts' if trial else next((e for e in EXAMS if raw.get('recipe_id') == recipe_id(e)), None)
    if exam is None: return [{'field':'recipe_id','code':'exi_unknown_recipe'}]
    errors=[]
    _differences(raw,template(exam,trial),'manifest',errors)
    if len(canonical(raw)) > MAX_MANIFEST_BYTES: errors.append({'field':'manifest','code':'exi_manifest_limit'})
    if sum(f['bytes'] for f in template(exam,trial)['files']) > MAX_PACKAGE_BYTES: errors.append({'field':'files','code':'exi_package_limit'})
    return errors


def validate(raw):
    errors=diagnose(raw)
    if errors: raise ValueError('exi_recipe_invalid: '+json.dumps(errors[:100]))
    return raw


def validate_request(raw, stage=None):
    keys(raw,{'manifest','video'},{'manifest','video'});validate(raw['manifest'])
    if raw['video'] not in raw['manifest']['videos']: raise ValueError('exi_request_video')
    if stage is not None and json.loads((Path(stage)/raw['video']['audio']['timeline']).read_text()) != raw['video']['timeline']:
        raise ValueError('exi_timeline_file_mismatch')
    return raw


def validate_command(raw):
    from contract import validate_command as legacy
    keys(raw,{'schema_version','delivery_id','operation','payload'},{'schema_version','delivery_id','operation','payload'})
    if type(raw['schema_version']) is not int or raw['schema_version']!=1 or str(uuid.UUID(raw['delivery_id']))!=raw['delivery_id']:
        raise ValueError('exi_command_invalid')
    op,p=raw['operation'],raw['payload']
    if op=='register_recipe': validate(p);return raw
    if op=='self_check':
        keys(p,{'contract_id'},{'contract_id'})
        if p['contract_id']!=CONTRACT_ID: raise ValueError('exi_contract_invalid')
        return raw
    if op in {'trial','start_series'}:
        allowed={'recipe_id','version','preflight_event_id'} | ({'approval'} if op=='start_series' else set())
        keys(p,allowed,allowed)
        if p['version']!='v1' or str(uuid.UUID(p['preflight_event_id']))!=p['preflight_event_id']: raise ValueError('exi_preflight_required')
        if op=='trial' and p['recipe_id']!=TRIAL_ID: raise ValueError('exi_single_en_trial_only')
        if op=='start_series' and p['recipe_id'] not in {recipe_id(e) for e in EXAMS}: raise ValueError('exi_series_recipe_required')
        legacy(dict(raw,payload={k:v for k,v in p.items() if k!='preflight_event_id'}))
        return raw
    return legacy(raw)


def contract_export():
    return {'contract_id':CONTRACT_ID,'renderer':RENDERER,'schema_version':1,'version':'v1','exams':list(EXAMS),'languages':list(LANGUAGES),
        'total_videos':78,'scenes':SCENES,'recipes':[template(e) for e in EXAMS],'trial_recipe':template(trial=True),
        'approved_inputs_sha256':hashlib.sha256(APPROVED_PATH.read_bytes()).hexdigest(),
        'contract_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'hu_job_ids':HU_JOBS,
        'input_keys':{'vo':'audio/<language>/narration-mp3','alignment':'timing/<language>/alignment-json','timeline':'timing/<language>/timeline-json'},
        'audio_policy':AUDIO_POLICY,'tight_cut':False,'publish':False,'concurrency':1,'batch_size':5,
        'trial_order':['ielts-en'],'series_order':list(EXAMS),'trial_in_series':'IELTS/en skipped only after verified archived trial; 77 further outputs',
        'timeline_changes_required':[],'video_fields':['video_id','language','exam','scene','width','height','duration_ms','timeline','audio'],
        'safe_zone':SAFE,'title_region':TITLE_REGION,'label_limits':APPROVED['label_limits'],
        'operations':{'register_recipe':{'schema_version':1,'delivery_id':'UUID','operation':'register_recipe','payload':'one exact recipe from recipes or trial_recipe'},
            'self_check':{'schema_version':1,'delivery_id':'UUID','operation':'self_check','payload':{'contract_id':CONTRACT_ID}},
            'trial':{'schema_version':1,'delivery_id':'UUID','operation':'trial','payload':{'recipe_id':TRIAL_ID,'version':'v1','preflight_event_id':'ACKed aggregate self_check event UUID'}},
            'start_series':{'schema_version':1,'delivery_id':'UUID','operation':'start_series','payload':{'recipe_id':recipe_id('ielts'),'version':'v1','preflight_event_id':'ACKed aggregate self_check event UUID',
                'approval':{'approval_id':'UUID','recipe_sha256':'canonical exact series recipe SHA256','trial_receipt_sha256':'canonical archived IELTS/en trial receipt SHA256','approved_at':'UTC epoch seconds','owner_authorized':True}}}},
        'preflight_required':'three exact 26-language recipes, 78 decoded audio/alignment/timeline inputs, three archived HU jobs, reviewed image/fonts/disk; ACK before trial or series',
        'archive_overwrite':False,'narration_regenerate':False}
