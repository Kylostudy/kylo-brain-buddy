# school-situations-hu-v2

Additive v2 of the Hungarian school-situation renderer (scenes
`school-situation-{tortes-egyenlet,trigonometria,analizis-zh,hidrosztatikai-nyomas}-hu-v2`).
Changes against v1 only: real phone crops from the v2 screenshot package fill the 845 px task
width (body text >= 44 px, else `school_screen_text_too_small`) and scroll when taller than the
field; the gold outro shows only the dog, the CTA and the topic question (no caption box,
`school_outro_duplicate_text`). Audio, timing, subtitles and scene lengths are the approved v1 data.
Trigonometria has no v2 recipe until the owner approves its re-recorded narration.
Installed only by `prepare-school-situations-v2-renderer.sh`; installation never renders.
