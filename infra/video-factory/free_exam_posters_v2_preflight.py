"""One read-only 189-video VPS report with size/hash receipts. Never claims or renders."""
import datetime
import json
import re
import shutil
import subprocess
from pathlib import Path

import free_exam_posters_v2 as ex
from free_exam_posters_v2_media import duration
from contract import digest
from storage import safe_path, checksum


def detail(error):
    text = str(error)
    return text if isinstance(error, ValueError) and re.fullmatch(r"fep_[a-z0-9_]+", text) else type(error).__name__


def input_check(root, manifest, video, measure_cache=None):
    files = {f["key"]:f for f in manifest["files"]}
    errors, checked = [], []
    measure_cache = measure_cache if measure_cache is not None else {}
    for scene in video["scenes"]:
        for stage, key in (("audio_checksum", scene["audio"]), ("alignment_checksum", scene["alignment"])):
            try:
                f, p = files[key], safe_path(root, key)
                if not p.is_file() or p.is_symlink() or p.stat().st_size != f["bytes"] or checksum(p) != f["sha256"]:
                    raise ValueError("fep_input_checksum")
                checked.append(key)
            except (ValueError, OSError, KeyError) as e:
                errors.append({"stage":stage, "key":key, "code":detail(e)})
        try:
            if scene["audio"] not in checked:
                raise ValueError("fep_audio_checksum_skipped")
            p = safe_path(root, scene["audio"])
            cache_key = (str(p), files[scene["audio"]]["sha256"])
            if cache_key not in measure_cache:
                measure_cache[cache_key] = duration(p)
            measure = measure_cache[cache_key]
            if abs(measure["seconds"] - scene["audio_duration_seconds"]) > .002 or measure["seconds"] > scene["frames"] / 30 + .002:
                raise ValueError("fep_audio_duration")
            checked.append("audio:" + scene["line"])
        except (ValueError, OSError, subprocess.SubprocessError, KeyError) as e:
            errors.append({"stage":"audio_decode", "key":scene["audio"], "code":detail(e)})
    errors.extend({"stage":"alignment", "key":e["field"], "code":e["code"]} for e in ex.alignment_errors(video, root))
    if not any(e["stage"] == "alignment" for e in errors):
        checked.append("alignments")
    required = ["audio:" + s["line"] for s in video["scenes"]]
    return {"video_id":video["video_id"], "checked":checked, "errors":errors, "ok":not errors,
        "skipped_checks":[s for s in required + ["alignments"] if s not in checked]}


def host_check(config, manifests):
    stage = "renderer_binding"
    try:
        r = config["renderers"][ex.RENDERER]
        reviewed = json.loads(Path("/etc/kylo-video-factory/reviewed-renderers.json").read_text())
        if r != reviewed.get(ex.RENDERER) or r.get("reviewed") is not True or r.get("scenes") != ex.SCENES or not re.fullmatch(r"sha256:[a-f0-9]{64}", r.get("image", "")):
            raise ValueError("fep_renderer_binding")
        stage = "renderer_digest"
        if subprocess.check_output(["docker", "image", "inspect", "--format", "{{.Id}}", r["image"]], text=True, timeout=30).strip() != r["image"]:
            raise ValueError("fep_renderer_digest")
        stage = "shared_fonts_and_glyphs"
        texts = []
        for m in manifests:
            for v in m["videos"]:
                texts.append(v["opening_display_name"])
                for s in v["scenes"]:
                    texts += [s["display"], *(s["overlay"] or [])]
        texts += ["kylo.study", ex.CONTRACT["visual"]["brand_slogan"]]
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
        stage = "local_visual_fonts"
        for family in ("Playfair Display", "Archivo"):
            matched = subprocess.check_output(["docker","run","--rm","--pull","never","--network","none","--read-only","--entrypoint","fc-match",r["image"],"--format=%{family}",family], text=True, timeout=30)
            if family not in matched.split(","):
                raise ValueError("fep_v2_font_not_loaded")
        stage = "disk_space"
        for key in ("work_root", "archive_root"):
            usage = shutil.disk_usage(config[key])
            if usage.free < config["min_free_bytes"] or usage.used / usage.total > config["max_disk_fraction"]:
                raise ValueError("fep_low_disk")
        stage = "legacy_self_check"
        from universal_runtime import self_check
        legacy = self_check(config)
        if legacy.get("ok") is not True:
            raise ValueError("fep_legacy_self_check")
        return {"image":r["image"], "legacy_self_check":legacy, "errors":[]}
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as e:
        return {"image":None, "errors":[{"stage":stage, "code":detail(e)}]}


def run(config, state):
    report = {"contract_id":ex.CONTRACT_ID, "contract_sha256":digest(ex.contract_export()), "pinned_contract_sha256":ex.CONTRACT_SHA256,
        "observed_at":datetime.datetime.now(datetime.timezone.utc).isoformat(), "recipe_hashes":{}, "videos":[], "errors":[],
        "vps_input_receipts":{}, "render_started":False, "tts_calls":0, "production_QA_pending":True, "overlay_human_reviewed":False}
    report["campaign_qa"] = dict(ex.CONTRACT["campaign_followup"], ok=False, series_authorized=False)
    report["skipped_checks"] = ["full_189_new_renderer_layout", "rtl_and_longest_new_renderer_layout", "vps_trial_media_and_archive_readback"]
    manifests = []
    with state.transaction() as db:
        for day in ex.DAYS:
            row = db.execute("SELECT * FROM recipes WHERE id=? AND version=?", (ex.recipe_id(day), ex.VERSION)).fetchone()
            if not row:
                report["errors"].append({"day":day, "stage":"registration", "code":"fep_recipe_missing"}); continue
            try:
                manifest = ex.validate(json.loads(row["manifest"]))
                if digest(manifest) != row["hash"]:
                    raise ValueError("fep_recipe_hash")
                manifests.append(manifest); report["recipe_hashes"][manifest["recipe_id"]] = row["hash"]
            except (ValueError, KeyError) as e:
                report["errors"].append({"day":day, "stage":"registration", "code":detail(e)})
    measure_cache = {}
    for manifest in manifests:
        root = safe_path(config["recipe_root"], manifest["recipe_id"] + "/" + ex.VERSION)
        for video in manifest["videos"]:
            report["videos"].append(input_check(root, manifest, video, measure_cache))
        for f in manifest["files"]:
            p = safe_path(root, f["key"])
            if p.is_file() and not p.is_symlink() and p.stat().st_size == f["bytes"] and checksum(p) == f["sha256"]:
                report["vps_input_receipts"][f["key"]] = {"key":f["key"], "bytes":f["bytes"], "sha256":f["sha256"], "vps_readback":True}
    host = host_check(config, manifests)
    report["errors"] += host.pop("errors")
    report.update(host)
    report["input_ok"] = len(report["videos"]) == 1 and all(v["ok"] for v in report["videos"])
    expected_inputs = len({f["key"] for r in ex.CONTRACT["recipes"] for f in r["files"]})
    report["readback_ok"] = len(report["vps_input_receipts"]) == expected_inputs
    report["expected_unique_inputs"] = expected_inputs
    report["ok"] = report["input_ok"] and report["readback_ok"] and len(report["recipe_hashes"]) == 1 and not report["errors"] and report["image"] is not None
    return report
