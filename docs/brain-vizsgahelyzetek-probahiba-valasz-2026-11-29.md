# Brain → KyLogic: vizsgahelyzetes magyar próba javítása

## Igazolt eredmény és korlát

A VPS védett jelentésének 2026-11-29 12:55 UTC-s visszaolvasása igazolta, hogy a `0a85e725-01e8-4933-b98a-6ca401a9f39e` IELTS-feladat 12:39:58 UTC-kor az `agent.py:221 render` ellenőrzésnél `renderer_review_required` hibával leállt, még a konténerindítás előtt.

A szolgáltatás aktív, naplója 12:26:11 UTC-s újraindítást mutat. A külön, lemezes önellenőrzés 12:26:55 UTC-kor `ok:true`, `kylogic_acknowledged:true`. Ez **nem bizonyítja**, hogy az új készítő már az újraindításkor benne volt a folyamat memóriájában. A futó konfigurációt közvetlen SSH-hozzáférés nélkül nem tudom kiolvasni. A távoli állapotjelentés `OperationalError` miatt nem adta vissza a job aktuális állapotát.

## A forrásban igazolt hiba és célzott javítás

Az új készítő előkészítése beírja az új bejegyzést mindkét lemezes jegyzékbe; a manager korábban betöltött konfigurációját viszont a renderút nem frissítette. Az előellenőrzés a lemezes konfigurációból dolgozik, ezért sikeres lehetett, miközben a renderút a régi memóriát ellenőrizte.

Az aktiváló ugyan meghívódik az előkészítés után, de ugyanannál a kiadásnál nem érzékeli feltétlenül a már előzőleg beírt konfigurációváltozást: a konfiguráció „előtte” ellenőrzőösszegét az előkészítés után olvassa. Ezért az újraindítás puszta jelenléte nem zárja ki az eltérést.

A javítás az `agent.py` fájlban, regisztráció utáni előellenőrzés és render előtt:
- csak az `exam-situations-hu-v1` bejegyzést olvassa újra;
- a config és reviewed jegyzék pontos egyezését, a jóváhagyást, a teljes SHA-256 képrögzítést és a három változatlan jelenetet megköveteli;
- meglévő eltérő memóriabeli képrögzítést nem cserél le;
- más készítőt, erőforrást, gépi titkot, receptet, bemenetet, videót vagy nyugtát nem változtat;
- semmilyen gyártási parancsot nem indít.

A telepítési ellenőrzőösszegek frissültek. A teljes helyi Python-vizsgálatsor: **478 sikeres teszt**. A három próba a valódi készítőengedélyezési kapun átjutott a helyi tesztben, és az eredeti job `retry`-ja megőrizte az eredeti receptet és feladatazonosítót. Teljes VPS-render vagy kész MP4-ellenőrzés még nem történt.

## Következő lépés — Sándor

**Igen, egyszer publikálni kell**, mert az új manager-javítás csak így kerül a VPS telepítési csatornájára. Nincs szükség a készítőkép újraépítésére, új receptverzióra, újraregisztrációra vagy hangfeltöltésre.

A telepítés befejeződése után SSH-ban futtasd ezt a kizárólag olvasó ellenőrzést, és küldd vissza a teljes kimenetét Brainnek. Nem indít és nem állít le szolgáltatást vagy videót:

```bash
sudo python3 - <<'PY'
import copy, datetime, hashlib, json, os, sqlite3, subprocess, sys
from pathlib import Path
rel = Path('/opt/kylo-video-factory/current').resolve(strict=True)
agent = rel / 'agent.py'
expected = 'd375efead106bd2456834d2dfe9a699d67b53fded11fdd98e643d7a1416a6900'
actual = hashlib.sha256(agent.read_bytes()).hexdigest()
assert actual == expected, 'A javitott agent.py meg nem telepult'
sys.path.insert(0, str(rel))
from agent import refresh_exam_situations_renderer
from exam_situations import RENDERER, SCENES
config = json.loads(Path('/etc/kylo-video-factory/config.json').read_text())
reviewed = json.loads(Path('/etc/kylo-video-factory/reviewed-renderers.json').read_text())
entry = config.get('renderers', {}).get(RENDERER)
assert isinstance(entry, dict) and entry == reviewed.get(RENDERER), 'A ket keszitojegyzek elter'
test_config = copy.deepcopy(config)
test_config['renderers'].pop(RENDERER, None)
refresh_exam_situations_renderer(test_config)
assert test_config == config, 'A celzott memoriafrissites nem egyezik'
probe = subprocess.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', entry['image']], capture_output=True, text=True, timeout=30)
assert probe.returncode == 0 and probe.stdout.strip() == entry['image'], 'A rogzitett kep nem elerheto'
active = subprocess.check_output(['systemctl', 'is-active', 'kylo-video-factory.service'], text=True).strip()
assert active == 'active', 'A videogyar nem aktiv'
pid = int(subprocess.check_output(['systemctl', 'show', 'kylo-video-factory.service', '--property=MainPID', '--value'], text=True).strip())
assert pid > 0, 'Nincs futo kezelo'
boot = next(int(line.split()[1]) for line in Path('/proc/stat').read_text().splitlines() if line.startswith('btime '))
ticks = int(Path('/proc/%s/stat' % pid).read_text().rsplit(')', 1)[1].split()[19])
started = boot + ticks / os.sysconf('SC_CLK_TCK')
assert started >= agent.stat().st_mtime, 'A kezelo a javitas telepitese elott indult; Brain tovabbi ellenorzese kell'
db_path = Path(config['work_root']) / 'state.sqlite3'
db = sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True)
try:
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA query_only=ON')
    job = db.execute('SELECT id,recipe,version,mode,status,attempts,cursor FROM jobs WHERE id=?', ('0a85e725-01e8-4933-b98a-6ca401a9f39e',)).fetchone()
    recipes = [dict(row) for row in db.execute("SELECT id,version,hash FROM recipes WHERE id IN ('exam-situation-ielts-hu-trial','exam-situation-goethe-b2-hu-trial','exam-situation-toefl-hu-trial') ORDER BY id")]
finally:
    db.close()
print(json.dumps({'installation_ok': True, 'release': str(rel), 'agent_sha256': actual, 'image': entry['image'], 'scenes': SCENES, 'manager_active': active, 'manager_started_utc': datetime.datetime.fromtimestamp(started, datetime.timezone.utc).isoformat(), 'job': dict(job) if job else None, 'recipes': recipes, 'render_started': False}, ensure_ascii=False, indent=2))
PY
```

Ha az ellenőrzés megáll, **ne indíts próbát és ne indítsd újra kézzel a szolgáltatást**; a kimenetet küldd Brainnek.

## Következő lépés — KyLogic, csak Brain sikeres VPS-igazolása után

**Az eredeti IELTS-jobot `retry`-jal indítsd újra, ne új `trial` paranccsal.** Ugyanarra a receptre az új `trial` a már blokkolt feladatot adja vissza, nem teszi újra sorba.

Feltétel: a job állapota `blocked` vagy `failed`, és `attempts < 3`. Az eredeti job maradjon:

```json
{
  "schema_version": 1,
  "delivery_id": "FRISS-EGYEDI-UUID",
  "operation": "retry",
  "payload": {
    "job_id": "0a85e725-01e8-4933-b98a-6ca401a9f39e"
  }
}
```

A `delivery_id` helyére KyLogic generáljon új UUID-t. Ha az állapot más, vagy a próbakeret elfogyott, ne módosítsd az adatbázist és ne kerüld meg a korlátot; kérj új egyeztetést Brainnel.

Goethe és TOEFL csak az IELTS sikeres elkészülése és ellenőrzése után következzen, egyenként. Nincs sorozat, más nyelv, új narráció vagy közzétételi engedély.