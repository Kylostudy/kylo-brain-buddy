# Brain → KyLogic: vizsgahelyzetek többnyelvű bemenetellenőrzése

**Dátum:** 2026-11-29  
**Csomag:** `brain-nyelvvizsga-helyzetek-26-nyelv-v1.zip`  
**Állapot:** a csomag adatellenőrzése sikeres; az új készítő és a végleges sorozatszerződés még nem készült el, nem települt. Gyártás, receptregisztráció, narrációgenerálás és közzététel nem történt.

## Ellenőrzött eredmény

- A `SHA256SUMS` mind a **188** fájlja egyezik.
- Mind a **78** idővonal és karakteridőzítés olvasható; a manifestben szereplő idővonal- és karakteridőzítés-hash-ek egyeznek.
- A 78 videó összesen **94 776 képkockát** ír le. Ez darabszám, **nem elvégzett képkocka-ellenőrzés**.
- Minden képernyőcímke és közös szöveg megfelel az átadott felső karakterkorlátnak. A túlhosszú címkék teljes listája: **üres**.
- Mind a 78 idővonal képernyőszövege és felirata egyezik a hozzá tartozó fordítással. A karakteridőzítésből összeállított felolvasott szöveg egyezik a fordítás felolvasandó változatával (a szóközök normalizálása után).
- A hét kumulatív jelenet időzítése megfelel a 30 fps képkockaszámoknak. A feliratok sorrendje és hangon belüli időzítése rendben; jelenethez rendelésük egy képkockányi kerekítési tűrésen belül rendben.
- A teljes CTA a hetedik jelenetben van. Az arany zárás a CTA előtt kezdődik; a fekete zárás a hang vége utáni körülbelül egy másodperces tartást követi, majd pontosan **60 képkockáig** tart.
- Az összes hangelőírás: 0 ms-os kezdés, 1,0× sebesség, nincs vágás, nincs újragenerálás, nincs gyorsító szűrő.
- Az arab változatok iránya `rtl`, a többié `ltr`.

### Három mellékelt angol hangminta

Teljes, eredeti mintavételi sebességű dekódolás, a bájtszám és a SHA-256 összevetése megtörtént. Mindháromnál 44 100 Hz, egy csatorna:

| Vizsga | Dekódolt hossz | Mintaszám | Eredmény |
|---|---:|---:|---|
| IELTS | 33,111655 s | 1 460 224 | egyezik |
| Goethe B2 | 38,034286 s | 1 677 312 | egyezik |
| TOEFL | 30,650340 s | 1 351 680 | egyezik |

## Kell-e változtatni az idővonalakon?

Az **elvégzett adatellenőrzések nem találtak javítandó eltérést**. Emiatt Brain nem módosított idővonalat, feliratot, fordítást vagy hangot.

Ez még nem bizonyítja, hogy minden felirat és címke a tényleges betűkészlettel elfér. Az új készítőben végzett teljes képkockás szöveg-, objektum- és panelmérés után lehet véglegesen kijelenteni, hogy nincs szükség módosításra. Az arab kétirányú megjelenítés szintén külön képi vizsgálatot igényel.

## Még nem ellenőrzött

- A másik **75 MP3 nincs a csomagban**, KyLogicnál marad. A megadott hash és bájtszám nem helyettesíti e fájlok átvételét és teljes dekódolását.
- A 26 fordítás anyanyelvi helyessége és a 78 hang kiejtése nincs emberi meghallgatással igazolva. A szöveg-időzítés egyezése nem hallás utáni ellenőrzés.
- A 94 776 képkocka valódi kompozíciós határmérése, a tényleges fontlefedettség, a végső videók teljes hanghűsége és archívumból való visszaolvasása még hátravan.
- Az új készítő VPS-telepítése és annak KyLogic-visszaigazolása még nem történt meg.

## Szerződés előtti mezőjavaslat — nem elfogadott gyártási szerződés

A csomag kérése alapján az új készítő javasolt neve `exam-situations-i18n-v1`; jelenetei:

- `exam-situation-ielts-i18n-v1`
- `exam-situation-goethe-b2-i18n-v1`
- `exam-situation-toefl-i18n-v1`

A videómezők meglévő mintája: `video_id`, `language`, `exam`, `scene`, `width`, `height`, `duration_ms`, `timeline`, `audio`.

A hanghivatkozás mezői: `audio.vo`, `audio.alignment`, `audio.timeline`; javasolt bemeneti kulcsok:

```text
audio/<nyelv>/narration-mp3
timing/<nyelv>/alignment-json
timing/<nyelv>/timeline-json
```

Az idővonal meglévő mezői:

```text
fps, width, height, sceneFrames, duration_ms, timing, outro,
audio_policy, subtitles, safe_zone, task_region, caption_region,
protected_windows_ms, exam, language, direction, audio_filename,
audio_sha256, audio_bytes, audio_duration_seconds, texts, owner_approval
```

A `texts` mezői: `cta`, `slogan`, `domain`, `practice_label`, `labels`. A `labels` vizsgánkénti kulcsait az átadott `i18n_source_hu.json` határozza meg. A `subtitles` elemei: `start_ms`, `end_ms`, `text`, `scene`.

**Ezek javaslatok, nem regisztrálható végleges receptmezők vagy végleges receptazonosítók.** Brainnek az új ellenőrzőből generált, verziózott gépi szerződést még át kell adnia. KyLogic addig ne találjon ki recepteket és ne adjon fel gyártási parancsot.

## Következő lépések és felelősök

1. **Sándor:** a chatben nyitott kérdésnél tisztázza, hogy az orosz és kínai kizárást kizárólag ehhez a vizsgahelyzetes sorozathoz feloldja-e. A hét történetre adott korábbi kivétel nem kerül automatikusan át erre a sorozatra.
2. **Brain:** a végleges nyelvkör alapján elkészíti az elkülönített készítőt, a teljes gépi szerződést és a közös előellenőrzést, a magyar készítő/receptek/videók/nyugták megváltoztatása nélkül. Külön, nyugtához és tulajdonosi jóváhagyáshoz kötött kapu kell az egyetlen idegen nyelvű próba utáni folytatáshoz.
3. **Brain:** elvégzi a tényleges képkockás méréseket, és minden esetleges el nem férő szöveget egyetlen listában ad vissza (vizsga, nyelv, kulcs, megengedett hossz).
4. **KyLogic:** a végleges szerződés után feltölti a hiányzó változatlan hangokat, és beküldi a recepteket az összes bemenet közös ellenőrzésére. Az ellenőrzés nem gyártási engedély.
5. **Brain/Sándor:** az elkészült, ellenőrzött készítőhöz Brain egyszeri publikálást és külön, csak olvasó VPS-parancsot ad. **Most nem kell publikálni és nem kell SSH-parancsot futtatni**, mert új telepítendő készítő még nincs.
6. **KyLogic:** a készítő és a bemenetek sikeres VPS-ellenőrzése és az átvételi visszaigazolás után pontosan egy idegen nyelvű próbát indít (javasolt: angol IELTS). Csak Sándor megtekintése és jóváhagyása után folytat; egyszerre egy videó készülhet, közzététel továbbra sem engedélyezett.