"""Reviewed, read-only validator overlay: lets the existing school-situations-hu-v2 image
accept only the owner-approved Hungarian trigonometria v2 trial.

The image, renderer source, v2 approved JSON and other topics stay unchanged; the overlay
is mounted solely for that exact recipe. No rendering, state writes or network here.
"""
import os
import stat
from pathlib import Path

from storage import checksum

RENDERER = "school-situations-hu-v2"
RECIPE_ID = "school-situation-trigonometria-hu-trial"
OVERLAYS = {
    "school_situations_v2.py": ("/app/validation/school_situations_v2.py", "VALIDATOR_SHA256"),
    "school-situations-v2-trig-approved.json": ("/app/validation/school-situations-v2-trig-approved.json",
        "13b0aafef966f5518b17b55737d41d70aa953189b68e06408c24142f8910538c"),
}
VALIDATOR_SHA256 = "2f3f0b0369e7ce3af709c764cd584b58f74c97d0b70095d7d37e695365ea5bc2"


def validator_mounts(manifest, renderer, root=None):
    if manifest.get("renderer") != RENDERER or manifest.get("recipe_id") != RECIPE_ID or manifest.get("version") != "v2":
        return []
    import school_situations_v2 as sc
    if renderer.get("reviewed") is not True or renderer.get("scenes") != sc.SCENES:
        raise ValueError("school_trig_overlay_review_required")
    base = Path(root) if root is not None else Path(__file__).resolve().parent
    mounts = []
    for name, (target, digest) in OVERLAYS.items():
        digest = VALIDATOR_SHA256 if digest == "VALIDATOR_SHA256" else digest
        path = base / name
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022
                or (os.geteuid() == 0 and info.st_uid != 0) or checksum(path) != digest):
            raise ValueError("school_trig_overlay_checksum_failed")
        mounts += ["-v", str(path) + ":" + target + ":ro"]
    return mounts
