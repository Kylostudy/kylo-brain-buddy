#!/usr/bin/env bash
# Owner-authorized activation of the long-running outbound manager (kylo-video-factory).
# Fail-closed: needs the verified staged release, the protected machine secret, the
# reviewed IELTS renderer from the Czech trial and a finished continuation preparation.
# Never touches /var/brain/archive content; never restarts during an active render.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo 'VF-AKT: root szükséges'; exit 2; }
SRC="$(cd "$(dirname "$0")" && pwd)"
VER="${1:?verzió szükséges}"
REL="/opt/kylo-video-factory/releases/$VER"
ETC=/etc/kylo-video-factory
LOG=/var/log/kylo-video-factory-start.log
cd "$SRC"
# Several renderer preparations finish around the same deploy; serialize activations.
exec 9>/run/lock/kylo-video-factory-activate.lock
flock -w 900 9 || { echo 'VF-AKT: másik aktiválás fut, időtúllépés'; exit 4; }
sha256sum --strict -c SHA256SUMS >/dev/null
[ -d "$REL" ] || { echo "VF-AKT: nincs előkészített változat: $VER"; exit 3; }
[ -f "$ETC/machine-secret" ] || { echo 'VF-AKT: hiányzik a gépi titok'; exit 3; }
[ "$(stat -c %a "$ETC/machine-secret")" = 600 ] || { echo 'VF-AKT: gépi titok jogosultsága hibás'; exit 3; }
[ -f "$ETC/ielts-trial.json" ] || { echo 'VF-AKT: hiányzik az ellenőrzött renderelő beállítás'; exit 3; }
[ -f /var/lib/kylo-video-factory/ielts-continuation-status.json ] || { echo 'VF-AKT: a folytatás előkészítése még nem kész'; exit 3; }
if systemctl is-active --quiet kylo-subject-factory.service; then
  echo 'VF-AKT: a régi gyártó még fut, átvétel tiltva'; exit 3
fi
# Complete the staged release with every checksum-listed runtime module (adds inputs.py).
for file in contract.py piggy.py piggy_i18n.py piggy_v2_runtime.py exam_simulator.py exam_sim_runtime.py exam_sim_caption.py exam_sim_caption_v2.tsx exam_sim_master_v2.tsx exam_sim_composition_v2.tsx exam_sim_master_v3.tsx exam_sim_composition_v3.tsx recipe_runtime.py seven_stories.py seven_media.py seven_preflight.py seven_audio.py seven_audio_runtime.py seven_audio_index.ts seven_caption_v2.py seven_media_v2.py seven_caption_timing_v2.ts seven_caption_index_v2.ts self-check-only.py seven-stories-approved.json storage.py verify.py state.py client.py agent.py inventory.py inputs.py universal.py universal_state.py universal_runtime.py universal_media.py; do
  if [ -e "$REL/$file" ]; then
    cmp -s "$SRC/$file" "$REL/$file" || { echo "VF-AKT: eltérő fájl a kiadásban: $file"; exit 3; }
  else
    install -m 644 "$SRC/$file" "$REL/$file"
  fi
done
CONFIG_BEFORE="$(sha256sum "$ETC/config.json" | cut -d' ' -f1)"
for file in exam_situations_i18n.py exam_situations_i18n_media.py exam_situations_i18n_preflight.py exam_situations_i18n_state.py exam-situations-i18n-approved.json exam_situations.py exam_situations_media.py exam_situations_preflight.py exam-situations-approved.json school_situations.py school_situations_media.py school_situations_preflight.py school-situations-approved.json school_situations_v2.py school_situations_v2_media.py school_situations_v2_preflight.py school-situations-v2-approved.json school-situations-v2-trig-approved.json school2_trig_runtime.py school_situations_i18n.py school_situations_i18n_media.py school_situations_i18n_preflight.py school_situations_i18n_state.py school-situations-i18n-contract.json school-situations-i18n-approved.json free_exam_posters_v4.py free_exam_posters_v4_media.py free_exam_posters_v4_preflight.py free_exam_posters_v4_state.py poster_topics.py poster_topics_media.py poster_topics_preflight.py poster_topics_state.py poster-topics-v1-contract.json free-exam-posters-v4-contract.json free-exam-posters-v4-slogans.json free_exam_posters_v3.py free_exam_posters_v3_media.py free_exam_posters_v3_preflight.py free_exam_posters_v3_state.py free-exam-posters-v3-contract.json free_exam_posters_v2.py free_exam_posters_v2_media.py free_exam_posters_v2_preflight.py free_exam_posters_v2_state.py free-exam-posters-v2-contract.json free-exam-posters-v2-identities.json free_exam_posters.py free_exam_posters_media.py free_exam_posters_preflight.py free_exam_posters_state.py free-exam-posters-v1-contract.json build_free_exam_posters.py seven_series.py seven_series_media.py seven_series_preflight.py seven_series_state.py monitoring.py failure_report.py renderer_error_codes.json renderer_error_codes_v2.json; do
  if [ -e "$REL/$file" ]; then
    cmp -s "$SRC/$file" "$REL/$file" || exit 3
  else
    install -m 644 "$SRC/$file" "$REL/$file"
  fi
done
# The same checksum-listed correction inventory is used in staging and activation.
while IFS= read -r file; do
  [[ "$file" =~ ^poster_topics_text_fix(_media)?\.py$ ]] || exit 3
  if [ -e "$REL/$file" ]; then
    cmp -s "$SRC/$file" "$REL/$file" || exit 3
  else
    install -m 644 "$SRC/$file" "$REL/$file"
  fi
done < "$SRC/poster-text-fix-runtime.txt"
# New exact campaigns share one verified inventory; installation never produces.
while IFS= read -r file; do
  [[ "$file" =~ ^poster_additions(_[a-z]+)?\.py$|^poster-topics-(zh-v2|batch2-v2|zh-v3)-contract\.json$ ]] || exit 3
  if [ -e "$REL/$file" ]; then
    cmp -s "$SRC/$file" "$REL/$file" || exit 3
  else
    install -m 644 "$SRC/$file" "$REL/$file"
  fi
done < "$SRC/poster-additions-runtime.txt"
python3 - "$ETC" <<'PY'
import json, os, sys
from pathlib import Path
etc = Path(sys.argv[1])
config = json.loads((etc / "config.json").read_text())
roots = config.get("read_roots", {})
if not isinstance(roots, dict) or set(roots) - {"brain-archive"} or roots.get("brain-archive", "/var/brain/archive") != "/var/brain/archive":
    raise SystemExit("VF-AKT: váratlan olvasási archívumgyökér")
config["read_roots"] = {"brain-archive": "/var/brain/archive"}
trial = json.loads((etc / "ielts-trial.json").read_text())
if config.get("agent_id") != "factory-finnish-vps-1":
    raise SystemExit("VF-AKT: váratlan ügynöknév")
if config.get("kylogic_origin") != "https://yqhipzwmgpopelfcenie.supabase.co/functions/v1/video-factory":
    raise SystemExit("VF-AKT: váratlan KyLogic cím")
renderer = trial.get("renderers", {}).get("ielts-promo-v1", {})
if not renderer.get("reviewed") or not str(renderer.get("image", "")).startswith("sha256:"):
    raise SystemExit("VF-AKT: nincs ellenőrzött renderelő")
config["renderers"] = {"ielts-promo-v1": renderer}
extra = etc / "reviewed-renderers.json"
# Fixed allowlist: additive renderer name -> the only scene it may render.
ALLOWED_EXTRA = {"ielts-promo-fonts-v1": ["ielts-promo-v1"], "exam-promo-profiles-v1": ["exam-promo-profiles-v1"], "exam-promo-profiles-safe-v2": ["exam-promo-profiles-safe-v2"], "exam-promo-profiles-safe-v3": ["exam-promo-profiles-safe-v3"], "exam-promo-profiles-safe-v4": ["exam-promo-profiles-safe-v4"], "exam-promo-universal-v1": ["exam-promo-universal-v1"]}
ALLOWED_EXTRA["piggy-bank-safe-v1"] = ["piggy-bank-v1"]
ALLOWED_EXTRA["piggy-bank-layout-safe-v2"] = ["piggy-bank-v1"]
ALLOWED_EXTRA["piggy-bank-multilang-safe-v1"] = ["piggy-bank-i18n-v1"]
ALLOWED_EXTRA["exam-simulator-safe-v1"] = ["exam-simulator-v1"]
ALLOWED_EXTRA["seven-stories-hu-v1"] = ["seven-stories-%s-hu-v1" % s for s in ("auto", "hajo", "hatizsak", "malacpersely-uj", "repulo", "szamlatorony", "ust")]
ALLOWED_EXTRA["exam-situations-hu-v1"] = ["exam-situation-%s-hu-v1" % e for e in ("ielts", "goethe-b2", "toefl")]
ALLOWED_EXTRA["seven-stories-i18n-safe-v1"] = ["seven-stories-%s-i18n-v1" % s for s in ("auto", "hajo", "hatizsak", "malacpersely-uj", "repulo", "szamlatorony", "ust")]
ALLOWED_EXTRA["school-situations-hu-v1"] = ["school-situation-%s-hu-v1" % t for t in ("tortes-egyenlet", "trigonometria", "analizis-zh", "hidrosztatikai-nyomas")]
ALLOWED_EXTRA["school-situations-hu-v2"] = ["school-situation-%s-hu-v2" % t for t in ("tortes-egyenlet", "trigonometria", "analizis-zh", "hidrosztatikai-nyomas")]
ALLOWED_EXTRA["exam-situations-i18n-v1"] = ["exam-situation-%s-i18n-v1" % e for e in ("ielts", "goethe-b2", "toefl")]
ALLOWED_EXTRA["school-situations-i18n-v1"] = ["school-situation-%s-i18n-v1" % t for t in ("tortes-egyenlet", "trigonometria", "analizis-zh", "hidrosztatikai-nyomas")]
ALLOWED_EXTRA["poster-topics-v1"] = ["poster-topic-%02d-v1" % i for i in range(1, 11)]
ALLOWED_EXTRA["free-exam-posters-v4"] = ["free-exam-poster-%02d-v4" % i for i in range(1, 8)]
ALLOWED_EXTRA["free-exam-posters-v3"] = ["free-exam-poster-01-v3"]
ALLOWED_EXTRA["free-exam-posters-v2"] = ["free-exam-poster-01-v2"]
ALLOWED_EXTRA["free-exam-posters-v1"] = ["free-exam-poster-%02d-v1" % i for i in range(1, 8)]
if extra.exists():
    import re
    additions = json.loads(extra.read_text())
    for name, entry in additions.items():
        if name not in ALLOWED_EXTRA or not entry.get("reviewed") or not re.fullmatch(r"sha256:[a-f0-9]{64}", str(entry.get("image", ""))) or entry.get("scenes") != ALLOWED_EXTRA[name]:
            raise SystemExit(f"VF-AKT: nem ellenőrzött kiegészítő renderelő: {name}")
        config["renderers"][name] = entry
config["takeover_approved"] = True
tmp = etc / "config.json.tmp"
tmp.write_text(json.dumps(config, indent=2))
os.chmod(tmp, 0o600)
os.replace(tmp, etc / "config.json")
PY
OLD="$(readlink /opt/kylo-video-factory/current 2>/dev/null || true)"
ln -sfn "$REL" /opt/kylo-video-factory/current.new
mv -T /opt/kylo-video-factory/current.new /opt/kylo-video-factory/current
install -m 644 "$REL/kylo-video-factory.service" /etc/systemd/system/kylo-video-factory.service
systemctl daemon-reload
systemctl enable kylo-video-factory.service >/dev/null 2>&1
if systemctl is-active --quiet kylo-video-factory.service; then
  if [ "$OLD" != "$REL" ] || [ "$CONFIG_BEFORE" != "$(sha256sum "$ETC/config.json" | cut -d' ' -f1)" ]; then
    if docker ps --format '{{.Names}}' | grep -qx kylo-video-factory-render; then
      echo 'VF-AKT: renderelés fut, az újraindítás a következő frissítésre marad'
    else
      # Planned activations must not consume the crash-loop start limit.
      systemctl reset-failed kylo-video-factory.service 2>/dev/null || true
      systemctl restart kylo-video-factory.service
      echo "VF-AKT: új változatra újraindítva: $VER"
    fi
  else
    echo "VF-AKT: már fut ($VER)"
  fi
else
  systemctl reset-failed kylo-video-factory.service 2>/dev/null || true
  systemctl start kylo-video-factory.service
  echo "VF-AKT: elindítva: $VER"
fi
sleep 45
{
  echo "=== $(date -u +%FT%TZ) indítás utáni napló ($VER) ==="
  journalctl -u kylo-video-factory.service -n 30 --no-pager -o short-iso 2>&1 || true
} >> "$LOG"
chmod 600 "$LOG"
echo "VF-AKT: szolgáltatás: $(systemctl is-active kylo-video-factory.service 2>&1 || true)"
journalctl -u kylo-video-factory.service -n 30 --no-pager -o short-iso 2>&1 | sed 's/^/VF-NAPLÓ: /' || true
