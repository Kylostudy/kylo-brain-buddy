"""Independent aggregate preflights using the same verified overlays as production."""
import json
import subprocess
from poster_additions import clone
import poster_topics_preflight as original
from poster_additions_runtime import validator_mounts, REVIEWED_IMAGE
from contract import digest

CODE = '''import json,sys
sys.path.insert(0,'/app/validation')
import poster_topics as ex
m=json.load(sys.stdin)['manifest']
e=ex.diagnose(m);n=0
if not e:
 for v in m['videos']:
  ex.validate_request({'manifest':m,'video':v});n+=1
print(json.dumps(dict(ex.contract_export(),recipe_sha256=ex.digest(m),videos_validated=n,errors=e,ok=not e and n==len(m['videos']))))
'''


def renderer_validation(scope, image, manifests):
    rows, errors = [], []
    for manifest in manifests:
        try:
            mounts=validator_mounts(manifest,dict(image=image,reviewed=True,scenes=scope.SCENES))
            cmd=['docker','run','--rm','-i','--pull','never','--network','none','--read-only','--cap-drop','ALL',
                 '--security-opt','no-new-privileges','--user','65532:65532','--entrypoint','python3',*mounts,image,'-c',CODE]
            result=subprocess.run(cmd,input=json.dumps({'manifest':manifest}).encode(),capture_output=True,check=True,timeout=180)
            if len(result.stdout)>65536:
                raise ValueError('pt_renderer_validation_invalid')
            got=json.loads(result.stdout)
            export=scope.contract_export()
            if (got.get('ok') is not True or got.get('errors') != [] or got.get('videos_validated') != len(manifest['videos'])
                    or got.get('recipe_sha256') != digest(manifest)
                    or any(got.get(k)!=export[k] for k in ('contract_id','contract_sha256','validator_sha256','overlay_sha256','image'))):
                raise ValueError('pt_addition_renderer_validation')
            rows.append({k:got[k] for k in ('contract_sha256','validator_sha256','overlay_sha256','recipe_sha256','videos_validated','ok')}
                | {'image':image,'errors':[]})
        except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as error:
            errors.append({'stage':'renderer_recipe_validation','code':original.detail(error)})
    return rows,errors


def run(config, state, scope):
    # Function-local namespaces reuse the existing bounded readback/font/disk checks.
    # Neither original.ex nor any global function is modified.
    host=clone(original.host_check,ex=scope,renderer_validation=lambda image,manifests:renderer_validation(scope,image,manifests))
    runner=clone(original.run,ex=scope,host_check=host)
    report=runner(config,state)
    report['overlay_sha256']=scope.contract_export()['overlay_sha256']
    if report.get('image') != REVIEWED_IMAGE:
        report['errors'].append({'stage':'renderer_binding','code':'pt_addition_review_required'});report['ok']=False
    return report
