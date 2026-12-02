"""One read-only 104-video report. Never registers, claims, renders or generates narration."""
import datetime
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

import school_situations_i18n as ex
from school_situations_i18n_media import duration
from contract import digest
from storage import safe_path, checksum


def detail(error):
    # Only a local fixed reason or exception type; never raw content.
    s = str(error)
    return s if isinstance(error, ValueError) and re.fullmatch(r"sci_[a-z0-9_]+", s) else type(error).__name__


def input_check(root, manifest, video):
    k = ex.keys_for(video["language"]); errors, checked = [], []
    files = {f["key"]: f for f in manifest["files"]}
    for key in k.values():
        try:
            f, p = files[key], safe_path(root, key)
            if not p.is_file() or p.is_symlink() or p.stat().st_size != f["bytes"] or checksum(p) != f["sha256"]:
                raise ValueError("sci_input_checksum")
            checked.append(key)
        except (ValueError, OSError, KeyError) as e:
            errors.append({"stage": "input_checksum", "key": key, "code": detail(e)})
    measure = None
    for stage, key in [("timeline", k["timeline"]), ("translations", k["translations"]), ("audio", k["vo"]), ("alignment", k["alignment"])]:
        if key not in checked:
            continue
        try:
            p = safe_path(root, key)
            if stage == "timeline":
                t = json.loads(p.read_text())
                found = ex.timeline_errors(video, t, files)
                if found:
                    raise ValueError(found[0]["code"])
            elif stage == "translations":
                tr = json.loads(p.read_text())
                if len(ex.title(tr, video["topic"])) != 2 or tr.get("cta") != t["texts"]["cta"]:
                    raise ValueError("sci_translations_invalid")
            elif stage == "audio":
                measure = duration(p)
                if abs(measure["seconds"] - video["audio_duration_seconds"]) > .002:
                    raise ValueError("sci_audio_duration")
            else:
                a = json.loads(p.read_text())
                chars, starts, ends = a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]
                if not 0 < len(chars) == len(starts) == len(ends) <= 50000:
                    raise ValueError("sci_alignment_invalid")
                for s, e in zip(starts, ends):
                    if any(type(n) not in (int, float) or not math.isfinite(n) for n in (s, e)) or not 0 <= s <= e <= video["audio_duration_seconds"] + .002:
                        raise ValueError("sci_alignment_invalid")
                if any(s > e for s, e in zip(starts, starts[1:])):
                    raise ValueError("sci_alignment_invalid")
            checked.append(stage)
        except (ValueError, KeyError, TypeError, OSError, NameError, subprocess.SubprocessError) as e:
            errors.append({"stage": stage, "key": key, "code": detail(e)})
    screens = ex.screen_errors(video["topic"], video["language"])
    errors += [{"stage": "screens", "key": s["field"], "code": s["code"]} for s in screens]
    if not screens:
        checked.append("screens")
    return {"video_id": video["video_id"], "checked": checked, "errors": errors, "audio_measurement": measure, "ok": not errors,
        "skipped_checks": [s for s in ("timeline", "translations", "audio", "alignment", "screens") if s not in checked]}


def host_check(config, manifests):
    stage = "renderer_binding"
    try:
        r = config["renderers"][ex.RENDERER]
        reviewed = json.loads(Path("/etc/kylo-video-factory/reviewed-renderers.json").read_text())
        if r != reviewed.get(ex.RENDERER) or r.get("reviewed") is not True or r.get("scenes") != ex.SCENES or not re.fullmatch(r"sha256:[a-f0-9]{64}", r.get("image", "")):
            raise ValueError("sci_renderer_binding")
        stage = "renderer_digest"
        if subprocess.check_output(["docker", "image", "inspect", "--format", "{{.Id}}", r["image"]], text=True, timeout=30).strip() != r["image"]:
            raise ValueError("sci_renderer_digest")
        stage = "shared_fonts_and_glyphs"
        texts = []
        for m in manifests:
            root = safe_path(config["recipe_root"], m["recipe_id"] + "/v1")
            for v in m["videos"]:
                k = ex.keys_for(v["language"])
                t = json.loads(safe_path(root, k["timeline"]).read_text()); tr = json.loads(safe_path(root, k["translations"]).read_text())
                texts += [t["texts"]["cta"], t["texts"]["topic_question"], *ex.title(tr, v["topic"]), *[s["text"] for s in t["subtitles"]]]
        code = '''import json,subprocess,sys
p=subprocess.run(['dpkg-query','-W','-f=${Status}\\n','fonts-noto-core','fonts-noto-cjk'],capture_output=True,text=True)
assert p.returncode==0 and p.stdout.splitlines()==['install ok installed']*2
covered=set()
for token in subprocess.check_output(['fc-list','--format','%{charset}\\n'],text=True).split():
 pair=token.split('-');covered.update(range(int(pair[0],16),int(pair[-1],16)+1))
assert all(ord(c) in covered for s in json.load(sys.stdin) for c in s if not c.isspace())
'''
        subprocess.run(["docker", "run", "--rm", "-i", "--pull", "never", "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--user", "65532:65532", "--entrypoint", "python3", r["image"], "-c", code], input=json.dumps(texts).encode(), capture_output=True, check=True, timeout=120)
        stage = "disk_space"
        for k in ("work_root", "archive_root"):
            u = shutil.disk_usage(config[k])
            if u.free < config["min_free_bytes"] or u.used / u.total > config["max_disk_fraction"]:
                raise ValueError("sci_low_disk")
        stage = "legacy_self_check"
        from universal_runtime import self_check
        legacy = self_check(config)
        if legacy.get("ok") is not True:
            raise ValueError("sci_legacy_self_check")
        return {"image": r["image"], "legacy_self_check": legacy, "errors": []}
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as e:
        return {"image": None, "errors": [{"stage": stage, "code": detail(e)}]}


def run(config, state):
    report = {"contract_id": ex.CONTRACT_ID, "contract_sha256": digest(ex.contract_export()), "pinned_contract_sha256": ex.CONTRACT_SHA256,
        "observed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "recipe_hashes": {}, "videos": [], "errors": [],
        "render_started": False, "tts_calls": 0, "production_QA_pending": True}
    manifests = []
    with state.transaction() as db:
        for topic in ex.TOPICS:
            row = db.execute("SELECT * FROM recipes WHERE id=? AND version=?", (ex.recipe_id(topic), ex.VERSION)).fetchone()
            if not row:
                report["errors"].append({"topic": topic, "stage": "registration", "code": "sci_recipe_missing"}); continue
            try:
                m = ex.validate(json.loads(row["manifest"]))
                if digest(m) != row["hash"]:
                    raise ValueError("sci_recipe_hash")
                manifests.append(m); report["recipe_hashes"][m["recipe_id"]] = row["hash"]
            except (ValueError, KeyError) as e:
                report["errors"].append({"topic": topic, "stage": "registration", "code": detail(e)})
    for m in manifests:
        root = safe_path(config["recipe_root"], m["recipe_id"] + "/v1")
        report["videos"] += [input_check(root, m, v) for v in m["videos"]]
    host = host_check(config, manifests)
    report["errors"] += host.pop("errors")
    report.update(host)
    report["input_ok"] = len(report["videos"]) == 104 and all(v["ok"] for v in report["videos"])
    report["ok"] = report["input_ok"] and len(report["recipe_hashes"]) == 4 and not report["errors"] and report["image"] is not None
    return report
