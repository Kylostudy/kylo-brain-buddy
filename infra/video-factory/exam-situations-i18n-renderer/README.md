# Exam situations — independent 26-language release

Only the fixed `/request.json` + `/recipe` data adapter is executable. The image derives
from the installed digest-reviewed Hungarian exam-situations image; all old names and
pins remain intact. Preparation installs and checks, but never queues any production.

`exam_situations_i18n.py` is the exact acceptance authority for three 26-language recipes
and one IELTS/en trial. Audio, character alignment and timeline input bytes are pinned
in `exam-situations-i18n-approved.json`. The same modules are embedded in the image and
used by the host. No uploaded code, URLs, fonts, speech generation or dynamic settings.

All translated labels, captions, CTA, practice label and slogan come from timeline data.
English/German exam tasks remain fixed. Every measured frame is checked in the actual
composition and again on the host; displayed task text is allowlisted. The entire
narration is muxed from zero at unchanged tempo with padding only and decoded for QA.

One ACKed 78-input preflight and the three archived HU jobs precede the sole IELTS/en
trial. Only subsequent explicit owner approval bound to that archived foreign trial
allows the ordered IELTS → Goethe B2 → TOEFL series. IELTS/en is not regenerated;
the first series begins at German. One active job globally, fail/pause stops sibling
exam jobs. Archive versioned keys never overwrite old videos or receipts.

Local evidence is distinct from VPS evidence: full browser/host frame readback can run
without production; installed image, full 78-audio decode and archived outputs must
also pass on the VPS. Native review of translations and pronunciation is not claimed.
