"""Exact additive poster contracts; never mutate the original validator or renderer."""
import hashlib
import importlib.util
import json
import re
import types
import uuid
from pathlib import Path
from contract import canonical, digest, keys

HERE = Path(__file__).resolve().parent
# A container-only legacy mount preserves the original validator's own contract path.
LEGACY_ROOT = HERE / 'legacy' if (HERE / 'legacy/poster_topics.py').is_file() else HERE
spec = importlib.util.spec_from_file_location('_poster_additions_legacy', LEGACY_ROOT / 'poster_topics.py')
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)
RENDERER = legacy.RENDERER
SCENES = legacy.SCENES
CONTRACT_FILES = {
    'kylo-poster-topics-20261214-zh-v2': ('poster-topics-zh-v2-contract.json', 'b2da09437d627e04e89d6677528565e44fa9ed0600e60239f3cafd2a07146dae'),
    # zh-v3 supersedes zh-v2 only by decoded-sample audio durations; zh-v2 stays pinned unchanged.
    'kylo-poster-topics-20261214-zh-v3': ('poster-topics-zh-v3-contract.json', 'dafccb32bc459afc990797703e4fb84f5d90d999d11131c84b96477c3b30bb03'),
    'kylo-poster-topics-20261224-v2': ('poster-topics-batch2-v2-contract.json', 'f93380253e04126bfaea5b3d3ef59caa7f95429767077228c76cb7c6d7115b4d'),
}

def clone(function, **overrides):
    """A private function namespace, never a shared-module/global monkey patch."""
    namespace = dict(function.__globals__, **overrides)
    return types.FunctionType(function.__code__, namespace, function.__name__, function.__defaults__, function.__closure__)

class Scope:
    def __init__(self, contract_id, name, expected):
        self.CONTRACT_ID = contract_id
        self.CONTRACT_PATH = HERE / name
        self.CONTRACT_SHA256 = hashlib.sha256(self.CONTRACT_PATH.read_bytes()).hexdigest()
        if self.CONTRACT_SHA256 != expected:
            raise ValueError('pt_addition_contract_checksum')
        self.CONTRACT = json.loads(self.CONTRACT_PATH.read_text())
        self.RECIPES = {r['recipe_id']:r for r in self.CONTRACT['recipes']}
        self.ORDER = [r['recipe_id'] for r in sorted(self.CONTRACT['recipes'], key=lambda r:r['topic_index'])]
        versions = {r['version'] for r in self.CONTRACT['recipes']}
        if len(versions) != 1:
            raise ValueError('pt_addition_contract_version')
        self.VERSION = versions.pop()
        self.RENDERER, self.SCENES = RENDERER, SCENES
        self.LANGUAGES = tuple(self.CONTRACT['languages'])
        self.RULES = self.CONTRACT['rules']
        self.IDENTITIES = self.CONTRACT['identities']
        self.TRIAL = self.CONTRACT['trial']
        self.SAFE, self.TITLE_REGION, self.BODY_REGION, self.OVERLAY_REGION = legacy.SAFE, legacy.TITLE_REGION, legacy.BODY_REGION, legacy.OVERLAY_REGION
        self.PCT, self.SLOGAN_FIELD = legacy.PCT, legacy.SLOGAN_FIELD
        self.alignment_errors = legacy.alignment_errors
        self.is_zh = self.LANGUAGES == ('zh',)
        self.digest = digest

    def template(self, rid):
        if rid not in self.RECIPES:
            raise ValueError('pt_addition_unknown_recipe')
        return json.loads(json.dumps(self.RECIPES[rid]))

    def video_errors(self, video):
        # Reuse all original structural/audio rules in an isolated namespace. The new
        # campaign has four exam kinds; only its pinned exam topics get IELTS's rules.
        projected = dict(video)
        projected['kind'] = 'ielts' if video.get('topic') in self.RULES['feedback_exam_topics'] else 'other'
        return clone(legacy.video_errors, LANGUAGES=self.LANGUAGES, RULES=self.RULES)(projected)

    def diagnose(self, raw):
        if not isinstance(raw, dict) or raw.get('recipe_id') not in self.RECIPES:
            return [{'field':'manifest', 'code':'pt_addition_unknown_recipe'}]
        errors = []
        legacy._differences(raw, self.template(raw['recipe_id']), 'manifest', errors)
        for v in raw.get('videos', []):
            if isinstance(v, dict):
                errors.extend(self.video_errors(v))
            else:
                errors.append({'field':'manifest.videos', 'code':'pt_type_mismatch'})
        return errors

    def validate(self, raw):
        if self.diagnose(raw):
            raise ValueError('pt_addition_recipe_invalid')
        return self.template(raw['recipe_id'])

    def validate_request(self, raw, stage=None):
        if not isinstance(raw, dict) or set(raw) != {'manifest','video'}:
            raise ValueError('pt_request_invalid')
        manifest = self.validate(raw['manifest'])
        # Canonical bytes distinguish booleans from numbers and reject extra fields.
        if canonical(raw['video']) not in [canonical(v) for v in manifest['videos']]:
            raise ValueError('pt_request_video')
        if stage is not None:
            errors = self.alignment_errors(raw['video'], stage)
            if errors:
                raise ValueError(errors[0]['code'])
        return raw

    def validate_command(self, raw):
        keys(raw, {'schema_version','delivery_id','operation','payload'}, {'schema_version','delivery_id','operation','payload'})
        if type(raw['schema_version']) is not int or raw['schema_version'] != 1 or str(uuid.UUID(raw['delivery_id'])) != raw['delivery_id']:
            raise ValueError('pt_command_invalid')
        op, p = raw['operation'], raw['payload']
        if op == 'register_recipe':
            self.validate(p)
        elif op == 'self_check':
            keys(p, {'contract_id'}, {'contract_id'})
            if p['contract_id'] != self.CONTRACT_ID:
                raise ValueError('pt_contract_invalid')
        elif op == 'trial':
            if self.is_zh:
                raise ValueError('pt_addition_no_new_trial')
            need = {'recipe_id','version','video_id','preflight_event_id'}
            keys(p, need, need)
            if (p['recipe_id'],p['version'],p['video_id']) != (self.TRIAL['recipe_id'], self.VERSION, self.TRIAL['video_id']):
                raise ValueError('pt_single_hu_trial_only')
            if str(uuid.UUID(p['preflight_event_id'])) != p['preflight_event_id']:
                raise ValueError('pt_preflight_required')
        elif op == 'start_series':
            need = {'recipe_id','version','preflight_event_id','approval'}
            keys(p, need, need)
            if p['recipe_id'] not in self.RECIPES or p['version'] != self.VERSION or str(uuid.UUID(p['preflight_event_id'])) != p['preflight_event_id']:
                raise ValueError('pt_series_preflight_required')
            a = p['approval']
            need = {'approval_id','recipe_sha256','trial_receipt_sha256','approved_at','owner_authorized'}
            keys(a,need,need)
            if (str(uuid.UUID(a['approval_id'])) != a['approval_id'] or a['owner_authorized'] is not True
                    or type(a['approved_at']) is not int or a['recipe_sha256'] != digest(self.template(p['recipe_id']))
                    or not re.fullmatch('[a-f0-9]{64}',str(a['trial_receipt_sha256']))):
                raise ValueError('pt_owner_trial_approval_required')
        else:
            raise ValueError('pt_addition_operation_invalid')
        return raw

    def contract_export(self):
        from poster_additions_runtime import inventory_digest, REVIEWED_IMAGE
        return {'contract_id':self.CONTRACT_ID,'contract_sha256':self.CONTRACT_SHA256,
            'validator_sha256':hashlib.sha256((HERE/'poster_additions_adapter.py').read_bytes()).hexdigest(),
            'overlay_sha256':inventory_digest(),'renderer':RENDERER,'image':REVIEWED_IMAGE,'scenes':SCENES,
            'version':self.VERSION,'package_sha256':self.CONTRACT['package_sha256'],
            'recipe_ids':self.ORDER,'recipe_sha256':{r:digest(self.template(r)) for r in self.ORDER},
            'languages':list(self.LANGUAGES),'total_videos':self.CONTRACT['total_videos'],
            'trial':self.TRIAL,'new_trial_allowed':not self.is_zh,'series_order':self.ORDER,
            'archive_overwrite':False,'narration_regenerate':False,'publish':False,
            'operations':['register_recipe','self_check','start_series'] + ([] if self.is_zh else ['trial'])}

SCOPES = {cid:Scope(cid,*values) for cid,values in CONTRACT_FILES.items()}

def targeted(raw):
    return isinstance(raw,dict) and (raw.get('recipe_id') in {r for s in SCOPES.values() for r in s.ORDER}
        or raw.get('campaign_id') in {s.CONTRACT['campaign_id'] for s in SCOPES.values()})

def scope_for(raw):
    for scope in SCOPES.values():
        if isinstance(raw,dict) and (raw.get('recipe_id') in scope.RECIPES or raw.get('contract_id') == scope.CONTRACT_ID or raw.get('campaign_id') == scope.CONTRACT['campaign_id']):
            return scope
    raise ValueError('pt_addition_unknown_recipe')


def command_targeted(raw):
    return isinstance(raw,dict) and isinstance(raw.get('payload'),dict) and (targeted(raw['payload']) or raw['payload'].get('contract_id') in SCOPES)
