#!/usr/bin/env python3
"""Build the exact seven-recipe poster contract from the reviewed offline ZIP contents.

Read-only for the source package. This never uploads, registers, renders, schedules or synthesizes.
"""
import argparse
import datetime
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

CAMPAIGN = "free-exam-posters-20261207-v1"
PACKAGE_SHA256 = "e27efff0223c20647b2809f9781b694764f062d0e09e86d0f888d98962458ca0"
SCHOOL_NAMES = {
    "hu":"Matek érettségi", "en":"school maths exam", "de":"Mathearbeit", "es":"examen de matemáticas",
    "fr":"examen de maths", "it":"esame di matematica", "pt":"exame de matemática", "nl":"wiskunde-examen",
    "pl":"egzaminu z matematyki", "cs":"zkoušku z matematiky", "sk":"skúšku z matematiky", "sl":"test iz matematike",
    "sr":"ispit iz matematike", "hr":"ispit iz matematike", "ro":"examenul de matematică", "el":"εξετάσεις μαθηματικών",
    "ru":"экзамену по математике", "no":"matteeksamen", "tr":"matematik sınavına", "ar":"اختبار الرياضيات",
    "hi":"गणित की परीक्षा", "ja":"数学のテスト", "ko":"수학 시험", "zh":"数学考试", "sv":"matteprovet",
    "da":"matematikeksamen", "fi":"matikankokeeseen",
}
PCT = re.compile(r"[0-9０-９٠-٩]\s*[%٪％]")


def opening_name(language, exam, spoken):
    if exam == "school-maths":
        return SCHOOL_NAMES[language]
    if language == "zh":
        return {"Cambridge":"剑桥", "IELTS":"雅思", "TOEFL":"托福"}.get(exam, spoken.split()[0])
    if language == "ja":
        return spoken.split("の")[0]
    if exam == "Goethe B2":
        for mark in (":", "—", "–", "،", "，"):
            if mark in spoken:
                return spoken.split(mark)[0].strip()
        return " ".join(spoken.split()[:3])
    for mark in (":", "—", "–", "،", "，"):
        if mark in spoken:
            return spoken.split(mark)[0].strip()
    return spoken.split()[0]


def audio_measure(path):
    data = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], timeout=30))
    streams = [s for s in data["streams"] if s["codec_type"] == "audio"]
    if len(streams) != 1:
        raise ValueError("fep_audio_stream")
    rate, channels = int(streams[0]["sample_rate"]), int(streams[0]["channels"])
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0",
        "-c:a", "pcm_s16le", "-f", "s16le", "-"], check=True, capture_output=True, timeout=120).stdout
    if not raw or len(raw) % (2 * channels):
        raise ValueError("fep_audio_decode")
    samples = len(raw) // (2 * channels)
    return {"seconds":samples / rate, "samples":samples, "sample_rate":rate, "channels":channels}


def build(source, zip_path):
    draft = json.loads((source / "campaign-draft.json").read_text())
    catalog = json.loads((source / "audio-catalog.json").read_text())
    overlays = json.loads((source / "percentage-overlays.json").read_text())
    approved = json.loads((source / "owner-approved-attempts.json").read_text())
    errors, warnings = [], []
    def error(scope, code):
        errors.append({"scope":scope, "code":code})
    package_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    if package_sha != PACKAGE_SHA256 or draft.get("campaign", {}).get("campaign_id") != CAMPAIGN:
        error("package", "fep_package_identity")
    listed = {}
    for line in (source / "SHA256SUMS").read_text().splitlines():
        m = re.fullmatch(r"([a-f0-9]{64}) [ *]?(.+)", line)
        if not m:
            error("SHA256SUMS", "fep_checksum_line"); continue
        h, name = m.groups(); listed[name] = h
        p = source / name
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != h:
            error(name, "fep_checksum_mismatch")
    disk = {str(p.relative_to(source)) for p in source.rglob("*") if p.is_file() and p.name != "SHA256SUMS"}
    for name in sorted(set(disk) | set(listed)):
        if name not in disk or name not in listed:
            if name in disk and not name.startswith("clips/"):
                # The immutable whole-ZIP hash pins metadata; retain the omitted per-file rows as warnings.
                warnings.append({"scope":name, "code":"fep_metadata_covered_only_by_package_hash"})
            else:
                error(name, "fep_checksum_inventory")
    byline = {(c["lang"], c["line"]):c for c in catalog}
    languages = sorted({v["language"] for v in draft["videos"]})
    if len(draft["videos"]) != 189 or len(languages) != 27 or set(overlays) != set(languages):
        error("campaign", "fep_campaign_counts")
    days = sorted({v["editorial_day"] for v in draft["videos"]})
    recipes = []
    video_reports = []
    audio_cache = {}
    for day_index, day in enumerate(days, 1):
        source_videos = [v for v in draft["videos"] if v["editorial_day"] == day]
        source_videos.sort(key=lambda v:(v["language"] != "hu", v["language"]))
        videos, files, seen_files = [], [], set()
        for sv in source_videos:
            lang, vid = sv["language"], sv["video_id"]
            verrors = []
            def ve(code):
                verrors.append({"code":code})
            scenes, timing, start = [], [], 0
            expected_scene_count = 6 if day == "2026-12-13" else 5
            if len(sv["scenes"]) != expected_scene_count:
                ve("fep_scene_count")
            for i, ss in enumerate(sv["scenes"]):
                c = byline.get((lang, ss["line"]))
                if c is None:
                    ve("fep_catalog_missing"); continue
                if ss["start_frame"] != start or type(ss["frames"]) is not int or ss["frames"] <= 0:
                    ve("fep_scene_frames")
                start += ss["frames"]
                timing.append({"start_ms":round((start - ss["frames"]) * 1000 / 30), "end_ms":round(start * 1000 / 30)})
                if (c["text"], c["spoken"], c["sha256"]) != (ss["display"], ss["spoken"], ss["audio_sha256"]):
                    ve("fep_catalog_mismatch")
                if c.get("speed") != 1.0 or c.get("machine_verified") is not True:
                    ve("fep_audio_policy")
                if lang == "hu" and c.get("owner_approved") is not True:
                    ve("fep_hu_owner_approval")
                audio_key = f'audio/{lang}/{ss["line"]}'
                alignment_key = f'alignment/{lang}/{ss["line"]}'
                for key, source_path, expected_sha in ((audio_key, c["file"], c["sha256"]), (alignment_key, c["alignment_file"], c["alignment_sha256"])):
                    p = source / source_path
                    if not p.is_file() or p.stat().st_size < 1 or hashlib.sha256(p.read_bytes()).hexdigest() != expected_sha:
                        ve("fep_input_checksum"); continue
                    if key not in seen_files:
                        seen_files.add(key)
                        files.append({"key":key, "bytes":p.stat().st_size, "sha256":expected_sha, "source_path":source_path})
                try:
                    a = json.loads((source / c["alignment_file"]).read_text())
                    chars, starts, ends = a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]
                    if "".join(chars) != ss["spoken"] or not 0 < len(chars) == len(starts) == len(ends):
                        ve("fep_alignment_text")
                    if any(type(n) not in (int, float) or not math.isfinite(n) for pair in (starts, ends) for n in pair):
                        ve("fep_alignment_bounds")
                    elif any(not 0 <= x <= y <= c["seconds"] + .002 for x, y in zip(starts, ends)) or any(x > y for x, y in zip(starts, starts[1:])):
                        ve("fep_alignment_bounds")
                except (ValueError, KeyError, TypeError, OSError):
                    ve("fep_alignment_json")
                measure_key = f'{lang}/{ss["line"]}'
                if measure_key not in audio_cache:
                    try:
                        audio_cache[measure_key] = audio_measure(source / c["file"])
                    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
                        audio_cache[measure_key] = None
                measure = audio_cache[measure_key]
                if measure is None:
                    ve("fep_audio_decode")
                elif abs(measure["seconds"] - c["seconds"]) > .002:
                    ve("fep_audio_duration")
                elif measure["seconds"] > ss["frames"] / 30 + .002:
                    ve("fep_audio_exceeds_scene")
                if PCT.search(ss["display"] + " " + ss["spoken"]):
                    ve("fep_invented_percentage")
                scenes.append({"line":ss["line"], "audio":audio_key, "alignment":alignment_key,
                    "display":ss["display"], "spoken":ss["spoken"], "start_frame":ss["start_frame"], "frames":ss["frames"],
                    "visual":ss["visual"], "overlay":ss["overlay"], "audio_duration_seconds":c["seconds"]})
            if start != sv["total_frames"]:
                ve("fep_total_frames")
            if not scenes:
                continue
            phrase = opening_name(lang, sv["exam"], scenes[0]["spoken"])
            display_name = SCHOOL_NAMES[lang] if sv["exam"] == "school-maths" else (sv["exam"] if sv["exam"] == "Goethe B2" else (scenes[0]["display"].split()[0] if lang == "zh" else opening_name(lang, sv["exam"], scenes[0]["display"])))
            if display_name not in scenes[0]["display"]:
                ve("fep_opening_display_name_missing")
            offset = scenes[0]["spoken"].find(phrase)
            opening_end = None
            if offset < 0:
                ve("fep_opening_name_missing")
            else:
                a = json.loads((source / sv["scenes"][0]["alignment"]).read_text())
                opening_end = a["character_end_times_seconds"][offset + len(phrase) - 1]
                if opening_end > 3.0:
                    ve("fep_opening_name_after_3s")
            if scenes[0]["visual"] != "exam-poster":
                ve("fep_exam_opening")
            if len(scenes) > 2 and (scenes[2]["line"] != "value-03" or scenes[2]["frames"] < 150 or scenes[2]["overlay"] != overlays[lang]):
                ve("fep_feedback_overlay")
            if scenes[-1]["line"] != "brand-01" or scenes[-1]["visual"] != "black-brand-outro" or scenes[-1]["frames"] < 96:
                ve("fep_black_outro")
            if scenes[-2]["visual"] != "gold-dog-cta":
                ve("fep_gold_cta")
            if day == "2026-12-13" and (len(scenes) != 6 or scenes[3]["line"] != "situation-05"):
                ve("fep_sunday_variant")
            video = {"video_id":vid, "language":lang, "direction":"rtl" if lang == "ar" else "ltr",
                "exam":sv["exam"], "angle":sv["angle"], "editorial_day":day, "day_index":day_index,
                "scene":f"free-exam-poster-{day_index:02d}-v1", "width":1080, "height":1920, "fps":30,
                "frames":start, "duration_ms":round(start * 1000 / 30), "scenes":scenes, "timing":timing,
                "opening_exam_name":phrase, "opening_display_name":display_name, "opening_exam_name_end_seconds":opening_end,
                "result_type":"practice_percentage", "official_exam_score":False, "publish":False,
                "overlay_human_reviewed":False}
            videos.append(video)
            for item in verrors:
                error(vid, item["code"])
            video_reports.append({"video_id":vid, "checked":["identity", "scene_timing", "audio_hashes", "alignment", "opening_name", "feedback_overlay", "outros"],
                "opening_exam_name_end_seconds":opening_end, "errors":verrors, "ok":not verrors,
                "skipped_checks":["vps_readback", "rendered_frame_audio_qa", "human_percentage_translation_review"]})
        recipes.append({"schema_version":1, "recipe_id":f"free-exam-posters-20261207-{day_index:02d}", "version":"v1",
            "renderer":"free-exam-posters-v1", "series":"poster", "campaign_id":CAMPAIGN, "day_index":day_index,
            "editorial_day":day, "languages":[v["language"] for v in videos], "files":files, "videos":videos,
            "publish":False, "render_authorized":False})
    hu_hashes = {c["sha256"] for c in approved.get("clips", []) if c["file"].startswith("final/hu/")}
    for c in catalog:
        if c["lang"] == "hu" and c["sha256"] not in hu_hashes:
            error(c["id"], "fep_hu_approval_receipt")
    contract = {"schema":"free-exam-posters-contract-v1", "campaign_id":CAMPAIGN, "package_sha256":package_sha,
        "languages":languages, "total_videos":sum(len(r["videos"]) for r in recipes), "recipes":recipes,
        "trial":{"recipe_id":"free-exam-posters-20261207-01", "version":"v1", "video_id":"free-exam-posters-20261207-v1-01-hu"},
        "rules":{"fps":30, "width":1080, "height":1920, "opening_exam_name_deadline_seconds":3.0,
            "feedback_min_frames":150, "black_outro_min_frames":96, "audio_policy":{"playback_rate":1, "trim":False, "regenerate":False, "speed_filters":[]},
            "percentage_value_allowed":False, "official_exam_score":False, "publish":False,
            "overlay_human_reviewed":False, "series_requires_archived_hu_trial_owner_approval":True}}
    report = {"schema":"free-exam-posters-local-report-v1", "observed_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "package_sha256":package_sha, "videos":video_reports, "unique_audio_measurements":audio_cache,
        "errors":errors, "warnings":warnings, "ok":not errors,
        "skipped_checks":["vps_size_hash_readback", "vps_renderer_image", "rendered_frame_and_audio_qa", "human_percentage_translation_review"],
        "render_started":False, "production_QA_pending":True}
    return contract, report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path); p.add_argument("zip", type=Path); p.add_argument("output", type=Path); p.add_argument("report", type=Path)
    args = p.parse_args()
    contract, report = build(args.source, args.zip)
    args.output.write_text(json.dumps(contract, ensure_ascii=False, indent=2) + "\n")
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"ok":report["ok"], "videos":len(report["videos"]), "errors":len(report["errors"]), "warnings":len(report["warnings"]),
        "contract_sha256":hashlib.sha256(args.output.read_bytes()).hexdigest()}, ensure_ascii=False))
    return 0 if report["ok"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
