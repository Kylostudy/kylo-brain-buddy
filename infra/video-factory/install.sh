#!/usr/bin/env bash
# Stage only: never starts a manager or interrupts the legacy factory.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo 'Root-approved host installation required'; exit 2; }
SRC="$(cd "$(dirname "$0")" && pwd)"
cd "$SRC"
sha256sum --strict -c SHA256SUMS
for exe in python3 docker ffmpeg ffprobe systemctl; do
  command -v "$exe" >/dev/null || { echo "VF: telepítés megállt: hiányzó hostprogram: $exe" >&2; exit 3; }
done
VERSION="$(sha256sum SHA256SUMS | cut -c1-16)"
REL="/opt/kylo-video-factory/releases/$VERSION"
if [ ! -d "$REL" ]; then
  mkdir -p "$REL"
  for file in contract.py piggy.py piggy_i18n.py piggy_v2_runtime.py exam_simulator.py exam_sim_runtime.py exam_sim_caption.py exam_sim_caption_v2.tsx exam_sim_master_v2.tsx exam_sim_composition_v2.tsx exam_sim_master_v3.tsx exam_sim_composition_v3.tsx recipe_runtime.py seven_stories.py seven_media.py seven_preflight.py seven_audio.py seven_audio_runtime.py seven_audio_index.ts seven_caption_v2.py seven_media_v2.py seven_caption_timing_v2.ts seven_caption_index_v2.ts self-check-only.py seven-stories-approved.json storage.py verify.py state.py client.py agent.py inventory.py inputs.py universal.py universal_state.py universal_runtime.py universal_media.py config.example.json kylo-video-factory.service SHA256SUMS; do
    install -m 644 "$SRC/$file" "$REL/$file"
  done
  for file in exam_situations_i18n.py exam_situations_i18n_media.py exam_situations_i18n_preflight.py exam_situations_i18n_state.py exam-situations-i18n-approved.json exam_situations.py exam_situations_media.py exam_situations_preflight.py exam-situations-approved.json school_situations.py school_situations_media.py school_situations_preflight.py school-situations-approved.json school_situations_v2.py school_situations_v2_media.py school_situations_v2_preflight.py school-situations-v2-approved.json school-situations-v2-trig-approved.json school2_trig_runtime.py school_situations_i18n.py school_situations_i18n_media.py school_situations_i18n_preflight.py school_situations_i18n_state.py school-situations-i18n-contract.json school-situations-i18n-approved.json free_exam_posters_v4.py free_exam_posters_v4_media.py free_exam_posters_v4_preflight.py free_exam_posters_v4_state.py poster_topics.py poster_topics_media.py poster_topics_preflight.py poster_topics_state.py poster-topics-v1-contract.json free-exam-posters-v4-contract.json free-exam-posters-v4-slogans.json free_exam_posters_v3.py free_exam_posters_v3_media.py free_exam_posters_v3_preflight.py free_exam_posters_v3_state.py free-exam-posters-v3-contract.json free_exam_posters_v2.py free_exam_posters_v2_media.py free_exam_posters_v2_preflight.py free_exam_posters_v2_state.py free-exam-posters-v2-contract.json free-exam-posters-v2-identities.json free_exam_posters.py free_exam_posters_media.py free_exam_posters_preflight.py free_exam_posters_state.py free-exam-posters-v1-contract.json build_free_exam_posters.py seven_series.py seven_series_media.py seven_series_preflight.py seven_series_state.py monitoring.py failure_report.py renderer_error_codes.json renderer_error_codes_v2.json; do
    install -m 644 "$SRC/$file" "$REL/$file"
  done
fi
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
mkdir -p /var/lib/kylo-video-factory/work /var/lib/kylo-video-factory/recipes /etc/kylo-video-factory
chmod 700 /etc/kylo-video-factory /var/lib/kylo-video-factory
if [ ! -e /etc/kylo-video-factory/config.json ]; then
  install -m 600 "$SRC/config.example.json" /etc/kylo-video-factory/config.json
fi
# No symlink activation, daemon reload, enable, restart or production write here.
python3 "$REL/inventory.py" > /var/lib/kylo-video-factory/inventory.json
echo "Staged release $VERSION; NOT activated, NOT producing. Review inventory, renderer, KyLogic and credentials first."