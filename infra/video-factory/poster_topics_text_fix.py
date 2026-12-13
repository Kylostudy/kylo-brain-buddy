"""Narrow read-only media-check correction; image, recipes and ACK gates stay immutable."""
import os
import re
import stat
from pathlib import Path
from storage import checksum
import poster_topics as ex

FIX_SHA256 = "65d14935dda394b775383b907c742d248861b5c80a315d8e9c173df0d21b2d50"
BASE_SHA256 = "a08a2efac2e314773bc7724c0b0683ba3823e98ed64e5c61bc44195264ff6fb7"
REVIEWED_IMAGE_PREFIX = "sha256:b82d8b0644ee"

def targeted(manifest, video):
    return (manifest.get("recipe_id") == ex.ORDER[8] and manifest.get("version") == ex.VERSION
        and manifest.get("renderer") == ex.RENDERER and video.get("language") in ("ar", "ja"))

def validator_mounts(manifest, video, renderer, root=None):
    if not targeted(manifest, video):
        return []
    ex.validate_request({"manifest": manifest, "video": video})
    image = renderer.get("image", "")
    if (renderer.get("reviewed") is not True or renderer.get("scenes") != ex.SCENES
            or not re.fullmatch(r"sha256:[a-f0-9]{64}", image) or not image.startswith(REVIEWED_IMAGE_PREFIX)):
        raise ValueError("pt_text_fix_review_required")
    base = Path(root) if root is not None else Path(__file__).resolve().parent
    for name, expected in (("poster_topics_media.py", BASE_SHA256), ("poster_topics_text_fix_media.py", FIX_SHA256)):
        path = base / name
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022
                or (os.geteuid() == 0 and info.st_uid != 0) or checksum(path) != expected):
            raise ValueError("pt_text_fix_checksum_failed")
    return ["-v", str(base / "poster_topics_text_fix_media.py") + ":/app/validation/poster_topics_media.py:ro"]
