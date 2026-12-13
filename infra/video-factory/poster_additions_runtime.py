"""Verified, fixed read-only overlays on the full unchanged reviewed image."""
import hashlib
import os
import stat
from pathlib import Path
from contract import digest
from poster_additions import SCOPES, scope_for

REVIEWED_IMAGE = 'sha256:b82d8b0644eeffdcd77bdbd4ff20290d8c32878cd33567fa9081285d06671b15'
PINS = {'poster_additions.py': 'd4a22ba27d3564d661b46feea3f36a4379e2e1ce1c95e7c8d95f3050d9cbb529', 'poster_additions_adapter.py': '3fd2599614e3c6ff0f26ef0bd76125c537a123d951863cbd1a8df000ec1c67b5', 'poster_additions_media.py': '10d7abac76fbfca4949aeda1fc1e7cedaf6e98e44f027eb30686e80eb36aabb9', 'poster-topics-zh-v2-contract.json': 'b2da09437d627e04e89d6677528565e44fa9ed0600e60239f3cafd2a07146dae', 'poster-topics-zh-v3-contract.json': 'dafccb32bc459afc990797703e4fb84f5d90d999d11131c84b96477c3b30bb03', 'poster-topics-batch2-v2-contract.json': 'f93380253e04126bfaea5b3d3ef59caa7f95429767077228c76cb7c6d7115b4d'}
LEGACY_PINS = {
    'poster_topics.py':'db1c5bbf5db83aadfd5eab52e7a868431e379fb33befca6db000e4d57a1c0dca',
    'poster-topics-v1-contract.json':'1a43b0a4a91a1b3077fdf751f025f38d12dcbb82568f1fd7e1d42dc630889304',
}

def inventory_digest():
    return digest(dict(PINS, **{'legacy/'+k:v for k,v in LEGACY_PINS.items()},
        runtime_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))


def validator_mounts(manifest, renderer, video=None, root=None):
    scope = scope_for(manifest)
    scope.validate(manifest)
    if video is not None:
        scope.validate_request({'manifest':manifest,'video':video})
    if renderer != {'image':REVIEWED_IMAGE,'reviewed':True,'scenes':scope.SCENES}:
        raise ValueError('pt_addition_review_required')
    base = Path(root) if root is not None else Path(__file__).resolve().parent
    mounts = []
    runtime_pin = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    for name, expected in {**PINS, **LEGACY_PINS, 'poster_additions_runtime.py':runtime_pin}.items():
        p=base/name;info=p.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022 or (os.geteuid()==0 and info.st_uid!=0)
                or hashlib.sha256(p.read_bytes()).hexdigest()!=expected):
            raise ValueError('pt_addition_overlay_checksum')
        if name in LEGACY_PINS:
            destination='/app/validation/legacy/'+name
        elif name == 'poster_additions_adapter.py':
            destination='/app/validation/poster_topics.py'
        elif name == 'poster_additions_media.py':
            destination='/app/validation/poster_topics_media.py'
        else:
            destination='/app/validation/'+name
        mounts += ['-v',str(p)+':'+destination+':ro']
        if name == 'poster_additions_adapter.py':
            mounts += ['-v',str(p)+':/app/validation/poster_additions_adapter.py:ro']
    # index.ts reads this path itself; the overlay is container-only, not a replacement.
    mounts += ['-v',str(base/scope.CONTRACT_PATH.name)+':/app/validation/poster-topics-v1-contract.json:ro']
    return mounts
