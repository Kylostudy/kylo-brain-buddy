#!/usr/bin/env python3
"""Build the exact ten-recipe poster-topics contract (26 languages, Chinese held back) from KyLogic's offline draft.

Read-only for the source package. Never uploads, registers, renders, schedules or synthesizes.
"""
import argparse
import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path

CAMPAIGN = "poster-topics-20261214-v1"
RENDERER = "poster-topics-v1"
VERSION = "v1"
EXCLUDED = {"zh": "owner_2026-12-12_cut_pauses_0ms_held_back"}
TRIAL_VIDEO = "poster-topics-20261214-v1-01-hu"
PCT = re.compile(r"[0-9０-９٠-٩]\s*[%٪％]")
HERE = Path(__file__).parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audio_measure(path):
    data = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], timeout=30))
    streams = [s for s in data["streams"] if s["codec_type"] == "audio"]
    if len(streams) != 1:
        raise ValueError("pt_audio_stream")
    rate, channels = int(streams[0]["sample_rate"]), int(streams[0]["channels"])
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0",
        "-c:a", "pcm_s16le", "-f", "s16le", "-"], check=True, capture_output=True, timeout=120).stdout
    if not raw or len(raw) % (2 * channels):
        raise ValueError("pt_audio_decode")
    return len(raw) // (2 * channels) / rate


def build(source, zip_path):
    source = Path(source)
    draft = json.loads((source / "campaign-draft.json").read_text())
    overlays = json.loads((source / "percentage-overlays.json").read_text())
    slogans = json.loads((source / "slogans.json").read_text())
    sums = {}
    for line in (source / "SHA256SUMS").read_text().splitlines():
        h, name = line.split(None, 1)
        sums[name.lstrip("*")] = h
    v4 = json.loads((HERE / "free-exam-posters-v4-contract.json").read_text())
    errors, warnings, cache = [], [], {}
    topics = []
    for v in draft["videos"]:
        if v["topic"] not in topics:
            topics.append(v["topic"])
    recipes = []
    for index, topic in enumerate(topics, 1):
        rid = f"poster-topics-20261214-{index:02d}-{topic}-v1"
        files, videos = {}, []
        langs = [v for v in draft["videos"] if v["topic"] == topic and v["language"] not in EXCLUDED]
        langs.sort(key=lambda v: (v["language"] != "hu", v["language"]))
        for v in langs:
            lang = v["language"]
            scenes, start = [], 0
            for s in v["scenes"]:
                for kind, src in (("audio", s["audio"]), ("alignment", s["alignment"])):
                    p = source / src
                    digest = sha(p)
                    if sums.get(src) != digest:
                        errors.append({"field":src, "code":"pt_package_checksum"})
                    if kind == "audio" and s.get("audio_sha256") != digest:
                        errors.append({"field":src, "code":"pt_draft_audio_checksum"})
                    files[f"{kind}/{lang}/{s['line']}"] = {"key":f"{kind}/{lang}/{s['line']}", "bytes":p.stat().st_size, "sha256":digest, "source_path":src}
                if s["audio"] not in cache:
                    cache[s["audio"]] = round(audio_measure(source / s["audio"]), 6)
                seconds = cache[s["audio"]]
                if abs(seconds - s["audio_duration_seconds"]) > .02:
                    warnings.append({"field":s["audio"], "code":"pt_draft_duration_differs", "draft":s["audio_duration_seconds"], "decoded":seconds})
                if seconds > s["frames"] / 30 + .002 or s["start_frame"] != start:
                    errors.append({"field":v["video_id"] + "/" + s["line"], "code":"pt_scene_frames"})
                scenes.append({"line":s["line"], "audio":f"audio/{lang}/{s['line']}", "alignment":f"alignment/{lang}/{s['line']}",
                    "display":s["display"], "spoken":s["spoken"], "start_frame":start, "frames":s["frames"], "visual":s["visual"],
                    "overlay":s["overlay"], "audio_duration_seconds":seconds})
                start += s["frames"]
            pt = v["poster_texts"]
            text = " ".join(list(pt.values()) + [s["display"] for s in scenes])
            if PCT.search(text):
                errors.append({"field":v["video_id"], "code":"pt_invented_percentage"})
            if v["brand_slogan"] != slogans[lang]:
                errors.append({"field":v["video_id"], "code":"pt_slogan"})
            if v["kind"] == "ielts":
                last = [s for s in scenes if s["visual"] == "exam-poster"][-1]
                if last["overlay"] != overlays[lang] or last["frames"] < 150:
                    errors.append({"field":v["video_id"], "code":"pt_feedback_overlay"})
            elif any(s["overlay"] for s in scenes):
                errors.append({"field":v["video_id"], "code":"pt_overlay_not_allowed"})
            videos.append({"video_id":v["video_id"], "language":lang, "direction":v["direction"], "topic":topic, "kind":v["kind"],
                "exam":v["exam"], "scene":f"poster-topic-{index:02d}-v1", "width":1080, "height":1920, "fps":30,
                "frames":start, "duration_ms":round(start * 1000 / 30),
                "timing":[{"start_ms":round(s["start_frame"] * 1000 / 30), "end_ms":round((s["start_frame"] + s["frames"]) * 1000 / 30)} for s in scenes],
                "opening_exam_name":v.get("opening_exam_name"), "opening_exam_name_end_seconds":v.get("opening_exam_name_end_seconds"),
                "poster_texts":{k:pt[k] for k in ("short_title", "headline", "highlight", "footer")},
                "result_type":v.get("result_type"), "official_exam_score":False, "grades_promised":False, "publish":False,
                "overlay_human_reviewed":False, "brand_slogan":v["brand_slogan"], "poster_identity":lang, "scenes":scenes})
        recipes.append({"schema_version":1, "recipe_id":rid, "version":VERSION, "renderer":RENDERER, "series":"poster",
            "campaign_id":CAMPAIGN, "topic_index":index, "topic":topic, "editorial_week":"2026-12-14",
            "languages":[v["language"] for v in videos], "files":list(files.values()), "videos":videos,
            "publish":False, "render_authorized":False})
    languages = sorted({v["language"] for r in recipes for v in r["videos"]})
    contract = {"schema":"kylo-poster-topics-v1-campaign-contract", "campaign_id":CAMPAIGN, "package_sha256":sha(zip_path),
        "languages":languages, "excluded_languages":EXCLUDED, "total_videos":sum(len(r["videos"]) for r in recipes), "recipes":recipes,
        "trial":{"recipe_id":recipes[0]["recipe_id"], "version":VERSION, "video_id":TRIAL_VIDEO},
        "rules":{"fps":30, "width":1080, "height":1920, "scene_counts":[3, 4, 5], "opening_exam_name_deadline_seconds":3.0,
            "feedback_min_frames":150, "black_outro_min_frames":96, "feedback_overlays":{k:overlays[k] for k in languages},
            "audio_policy":{"playback_rate":1, "trim":False, "regenerate":False, "speed_filters":[]},
            "percentage_value_allowed":False, "official_exam_score":False, "grades_promised":False, "publish":False,
            "overlay_human_reviewed":False, "series_requires_archived_hu_trial_owner_approval":True,
            "poster_text_layout":"headline large, highlight under it, scene caption, footer at bottom; short_title is metadata only"},
        "identities":{k:v4["identities"][k] for k in languages}, "system_fonts":v4["system_fonts"], "local_fonts":v4["local_fonts"],
        "slogans":{k:slogans[k] for k in languages},
        "approvals":{"hu_narration_owner_approved_at":"2026-12-12T16:51:00Z", "hu_slogan_owner_decision":"2026-12-12: a te AI magántanárod (new videos only)",
            "ru_zh_scope":"owner 2026-12-12: allowed only inside this campaign; zh held back for this release", "others_machine_only":True},
        "preservation":{"v4_contract_sha256":sha(HERE / "free-exam-posters-v4-contract.json"), "new_narration":False, "archive_overwrite":False}}
    report = {"schema":"poster-topics-local-report-v1", "observed_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "videos":contract["total_videos"], "unique_audio_decoded":len(cache), "errors":errors, "warnings":warnings, "ok":not errors,
        "render_started":False}
    return contract, report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path); p.add_argument("zip", type=Path); p.add_argument("output", type=Path); p.add_argument("report", type=Path)
    a = p.parse_args()
    contract, report = build(a.source, a.zip)
    a.output.write_text(json.dumps(contract, ensure_ascii=False, indent=1) + "\n")
    a.report.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({"ok":report["ok"], "videos":report["videos"], "errors":len(report["errors"]), "warnings":len(report["warnings"]),
        "contract_sha256":sha(a.output)}))
    return 0 if report["ok"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
