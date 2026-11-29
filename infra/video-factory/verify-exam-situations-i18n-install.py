#!/usr/bin/env python3
"""Fixed read-only installation proof: no render, registration, secrets or arbitrary command."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

SOURCE=Path(__file__).resolve().parent
CURRENT=Path('/opt/kylo-video-factory/current').resolve()
FILES=('agent.py','recipe_runtime.py','state.py','exam_situations_i18n.py','exam_situations_i18n_media.py','exam_situations_i18n_preflight.py','exam_situations_i18n_state.py','exam-situations-i18n-approved.json')

def run(source=SOURCE,current=CURRENT,etc=Path('/etc/kylo-video-factory')):
    result={'install_ok':False,'current_release':current.name,'files':{},'errors':[],'render_started':False,'recipes_registered':False,'tts_calls':0}
    for name in FILES:
        try:
            p=current/name
            if p.is_symlink() or not p.is_file() or p.read_bytes()!=(source/name).read_bytes(): raise ValueError('exi_installed_file_mismatch')
            result['files'][name]=hashlib.sha256(p.read_bytes()).hexdigest()
        except (OSError,ValueError) as e:result['errors'].append({'file':name,'code':str(e) if isinstance(e,ValueError) else type(e).__name__})
    stage='renderer_binding'
    try:
        sys.path.insert(0,str(source));import exam_situations_i18n as ex
        config=json.loads((etc/'config.json').read_text());reviewed=json.loads((etc/'reviewed-renderers.json').read_text());r=config['renderers'][ex.RENDERER]
        if r!=reviewed.get(ex.RENDERER) or r.get('reviewed') is not True or r.get('scenes')!=ex.SCENES: raise ValueError('exi_renderer_binding')
        stage='renderer_digest'
        import re
        if not re.fullmatch(r'sha256:[a-f0-9]{64}',r.get('image','')): raise ValueError('exi_renderer_digest')
        if subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',r['image']],text=True,timeout=30).strip()!=r['image']:raise ValueError('exi_renderer_digest')
        result.update({'renderer':ex.RENDERER,'image':r['image'],'scenes':r['scenes'],'contract_id':ex.CONTRACT_ID,'approved_inputs_sha256':ex.contract_export()['approved_inputs_sha256']})
        stage='manager_active'
        if subprocess.run(['systemctl','is-active','--quiet','kylo-video-factory.service'],timeout=30).returncode!=0: raise ValueError('exi_manager_inactive')
    except (OSError,KeyError,ValueError,subprocess.SubprocessError) as e:result['errors'].append({'stage':stage,'code':str(e) if isinstance(e,ValueError) and str(e).startswith('exi_') else type(e).__name__})
    result['install_ok']=not result['errors'];return result

if __name__=='__main__':
    result=run();print(json.dumps(result,ensure_ascii=False,indent=2));raise SystemExit(0 if result['install_ok'] else 1)
