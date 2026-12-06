import array
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import free_exam_posters_v4_media as media
from agent import poster_reference


def clip(path, seconds, hz):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={hz}:sample_rate=44100:duration={seconds}",
                    "-c:a", "libmp3lame", "-b:a", "128k", "-f", "mp3", str(path)], check=True)


def video(lang, frames):
    scenes = [{"audio": f"audio/{lang}/line-{i}", "frames": f} for i, f in enumerate(frames)]
    return {"scenes": scenes, "frames": sum(frames)}


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
class PosterReferenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "recipe"
        self.scratch = Path(self.tmp.name) / "job"
        self.scratch.mkdir()
        # Monday order: the longer ar video is verified before the shorter cs one in the same job directory.
        self.long = video("ar", [150, 150, 150, 96, 84])
        self.short = video("cs", [120, 107, 150, 96, 96])
        for v, hz in ((self.long, 440), (self.short, 660)):
            for s in v["scenes"]:
                p = self.root / s["audio"]
                p.parent.mkdir(parents=True, exist_ok=True)
                clip(p, round(s["frames"] / 30 - .4, 3), hz)

    def tearDown(self):
        self.tmp.cleanup()

    def test_shared_reference_path_reused_previous_video(self):
        """Reproduces the job 542ea302 failure: the second video's check read the first video's reference."""
        stale = self.scratch / "poster-reference.s16le"
        media.audio_graph([self.root / s["audio"] for s in self.long["scenes"]], [s["frames"] for s in self.long["scenes"]], stale)
        try:
            media.audio_graph([self.root / s["audio"] for s in self.short["scenes"]], [s["frames"] for s in self.short["scenes"]], stale)
        except subprocess.CalledProcessError:
            return  # older ffmpeg fails loudly instead of silently keeping the stale file
        self.assertEqual(stale.stat().st_size // 2, self.long["frames"] * 1600)

    def test_each_video_gets_its_own_exact_reference(self):
        (self.scratch / "poster-reference.s16le").write_bytes(b"\0" * 3200 * 1000)
        for v in (self.long, self.short, self.long):
            ref = poster_reference(media, self.root, v, self.scratch)
            self.assertEqual(len(ref), v["frames"] * 1600)
        self.assertEqual(sorted(p.name for p in self.scratch.iterdir()), ["poster-reference.s16le"])

    def test_reference_must_match_video_length(self):
        wrong = dict(self.short, frames=self.short["frames"] + 1)
        with self.assertRaisesRegex(ValueError, "fep_reference_length"):
            poster_reference(media, self.root, wrong, self.scratch)

    def test_encoded_output_is_never_shorter_than_its_own_reference(self):
        v = self.short
        out = self.scratch / "out.m4a"
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y"] + sum((["-i", str(self.root / s["audio"])] for s in v["scenes"]), [])
        f = [f"[{i}:a:0]apad=whole_dur={s['frames'] / 30:.12f}[a{i}]" for i, s in enumerate(v["scenes"])]
        f.append("".join(f"[a{i}]" for i in range(len(f))) + f"concat=n={len(f)}:v=0:a=1,apad=whole_dur={v['frames'] / 30:.12f}[out]")
        subprocess.run(cmd + ["-filter_complex", ";".join(f), "-map", "[out]", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", str(out)], check=True)
        metrics = media.waveform_metrics(poster_reference(media, self.root, v, self.scratch), media.pcm(out))
        self.assertGreaterEqual(metrics["actual_samples"], metrics["reference_samples"])


if __name__ == "__main__":
    unittest.main()
