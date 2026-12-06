#!/usr/bin/env bash
# Additive 189-video v4 free-exam poster campaign renderer: install + render-free self-check only.
# No recipe, narration, render or series. Skips the build while its pinned reviewed image still exists.
set -euo pipefail
[ "$(id -u)" = 0 ] || exit 2
SRC="${1:?source required}"
VER="${2:?manager version required}"
if python3 - "$SRC" <<'PY'
import json,subprocess,sys
sys.path.insert(0,sys.argv[1])
from free_exam_posters_v4 import RENDERER,SCENES
try:
    e=json.load(open('/etc/kylo-video-factory/reviewed-renderers.json')).get(RENDERER)
    p=subprocess.run(['docker','image','inspect','--format','{{.Id}}',e['image']],capture_output=True,text=True,timeout=30)
    ok=e.get('reviewed') is True and e.get('scenes')==SCENES and p.returncode==0 and p.stdout.strip()==e['image']
except Exception:
    ok=False
raise SystemExit(0 if ok else 1)
PY
then
  echo 'FEP: pinned reviewed image already present; build skipped'
  exit 0
fi
cd "$SRC/free-exam-posters-v4-renderer"
sha256sum --strict -c SHA256SUMS
HASH="$(sha256sum SHA256SUMS | cut -c1-16)"
STAGE="/opt/kylo-video-factory/renderer-releases/free-exam-posters-v4-$HASH"
mkdir -p "$STAGE"
while read -r sha name; do
  name="${name#\*}"
  mkdir -p "$STAGE/$(dirname "$name")"
  if [ -e "$STAGE/$name" ]; then
    [ "$(sha256sum "$STAGE/$name" | cut -d' ' -f1)" = "$sha" ] || exit 3
  else
    install -m 644 "$name" "$STAGE/$name"
  fi
done < SHA256SUMS
cp SHA256SUMS "$STAGE/SHA256SUMS"
(cd "$STAGE" && sha256sum --strict -c SHA256SUMS)
BASE="$(python3 - <<'PY'
import json,re,subprocess
from pathlib import Path
a=json.loads(Path('/etc/kylo-video-factory/reviewed-renderers.json').read_text())
b=json.loads(Path('/etc/kylo-video-factory/config.json').read_text())['renderers']
for name in ('exam-situations-hu-v1',):
    r=a.get(name)
    if not isinstance(r,dict) or r!=b.get(name) or r.get('reviewed') is not True or r.get('scenes')!=['exam-situation-%s-hu-v1'%e for e in ('ielts','goethe-b2','toefl')] or not re.fullmatch(r'sha256:[a-f0-9]{64}',str(r.get('image',''))):
        continue
    p=subprocess.run(['docker','image','inspect','--format','{{.Id}}',r['image']],capture_output=True,text=True)
    if p.returncode==0 and p.stdout.strip()==r['image']:
        print(r['image']);break
else: raise SystemExit('fep_reviewed_font_base_unavailable')
PY
)"
[[ "$BASE" =~ ^sha256:[a-f0-9]{64}$ ]] || exit 3
docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65532:65532 --entrypoint /usr/bin/python3 "$BASE" -c 'import subprocess; p=subprocess.run(["dpkg-query","-W","-f=${Status}\n","fonts-noto-core","fonts-noto-cjk"],capture_output=True,text=True); assert p.returncode==0 and p.stdout.splitlines()==["install ok installed"]*2, "fep_font_packages_unavailable"'
# Dockerfile FROM interprets a bare sha256 image ID as a remote repository.
# Use an isolated local alias, verified back to the full reviewed ID, with the
# classic builder so it consumes the local image instead of resolving a registry.
BASE_ALIAS="kylo-fep-v4-reviewed-base:${BASE#sha256:}"
docker image tag "$BASE" "$BASE_ALIAS"
[ "$(docker image inspect --format '{{.Id}}' "$BASE_ALIAS")" = "$BASE" ] || exit 3
DOCKER_BUILDKIT=0 docker build --pull=false --build-arg "REVIEWED_FONT_BASE=$BASE_ALIAS" --tag "kylo-free-exam-posters-v4:reviewed-$HASH" "$STAGE"
[ "$(docker image inspect --format '{{.Id}}' "$BASE_ALIAS")" = "$BASE" ] || exit 3
IMAGE="$(docker image inspect --format '{{.Id}}' "kylo-free-exam-posters-v4:reviewed-$HASH")"
[[ "$IMAGE" =~ ^sha256:[a-f0-9]{64}$ ]] || exit 3
docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65532:65532 --entrypoint /bin/echo "$IMAGE" image_ok
# Render-free smoke: pinned validators import, the trial contract rejects an empty recipe, tools exist.
docker run --rm --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 65532:65532 --entrypoint /usr/bin/python3 "$IMAGE" -c 'import sys,shutil;sys.path.insert(0,"/app/validation");import free_exam_posters_v4 as ex,free_exam_posters_v4_media;assert ex.diagnose({});recipe=ex.template(1);[ex.validate_request({"manifest":ex.template(d),"video":v}) for d in ex.DAYS for v in ex.template(d)["videos"]];assert recipe["videos"][0]["video_id"]==ex.REUSED["video_id"] and len(ex.RECIPES)==7;assert shutil.which("ffmpeg") and shutil.which("bun") and shutil.which("/usr/bin/chromium");print("fep_smoke_ok")'
exec 8>/run/lock/kylo-video-production.lock
flock -w 7500 8 || { echo 'FEP: active production preserved'; exit 3; }
# Exact additive change only; prep never activates the manager or registers recipes. Never repair/replace an occupied renderer ID here.
python3 - "$IMAGE" "$SRC" "$BASE" "$HASH" <<'PY'
import datetime,hashlib,json,os,sys
from pathlib import Path
p=Path('/etc/kylo-video-factory/reviewed-renderers.json')
entries=json.loads(p.read_text())
sys.path.insert(0,sys.argv[2])
from free_exam_posters_v4 import SCENES, RENDERER, contract_export
entry={'image':sys.argv[1],'reviewed':True,'scenes':SCENES}
old=entries.get(RENDERER)
if old is not None and old!=entry: raise SystemExit('immutable_renderer_conflict')
config=json.loads(Path('/etc/kylo-video-factory/config.json').read_text())
old_config=config.get('renderers',{}).get(RENDERER)
if old_config is not None and old_config!=entry: raise SystemExit('immutable_renderer_conflict')
if old is None:
    entries[RENDERER]=entry
    temp=p.with_suffix('.sci.tmp');temp.write_text(json.dumps(entries,indent=2));os.chmod(temp,0o600);os.replace(temp,p)
config['renderers'][RENDERER]=entry
c=Path('/etc/kylo-video-factory/config.json')
temp=c.with_suffix('.sci.tmp');temp.write_text(json.dumps(config,indent=2));os.chmod(temp,0o600);os.replace(temp,c)
status={'installed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'renderer':RENDERER,'image':sys.argv[1],'reviewed_font_base':sys.argv[3],'source_release':sys.argv[4],'scenes':SCENES,'contract_id':contract_export()['contract_id'],'package_sha256':contract_export()['package_sha256'],'render_started':False,'recipes_registered':False,'production_ready':False}
p=Path('/var/lib/kylo-video-factory/free-exam-posters-v4-renderer-status.json')
temp=p.with_suffix('.sci.tmp');temp.write_text(json.dumps(status,indent=2));os.chmod(temp,0o600);os.replace(temp,p)
PY
# A separate diagnostic process sends only its own event, never starts the manager.
python3 "$SRC/self-check-only.py"
echo "FEP: free-exam-posters-v4 installed ($IMAGE); 189-video campaign contract; series only after ACKed preflight and owner approval; no render, narration, recipe or series started"
