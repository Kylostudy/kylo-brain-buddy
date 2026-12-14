#!/usr/bin/env python3
"""Hangarchívum fogadó (audio-vps-transfer-20261214-v1).

Ellenőrzött, folytatható, felülírás nélküli letöltés a Cloud-oldali privát
tárolóból a VPS végleges archívumába. Linket és kulcsot soha nem naplóz;
semmit nem töröl az archívumból, programot nem futtat a csomagokból.
"""
import concurrent.futures
import datetime
import fcntl
import hashlib
import json
import os
import posixpath
import shutil
import stat
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile

TRANSFER_ID = "audio-vps-transfer-20261214-v1"
MANIFEST_PINS = {
    "summary": (37575, "e072ab363c97d04dfd124fc4820fbfebbbba62fe8b751d00139d50ad0b55c87a"),
    "packages": (21333757, "829a796021264b97954095e62a922b9599249d6610661d4a380d80d373fdec31"),
    "clips": (4789005, "201dd2d34b91e9492630475c1392e92db0089b11a217f9d1b724b34cface887a"),
}
EXPECTED = {"packages": 75, "package_bytes": 4742139947, "inner_files": 59244,
            "inner_bytes": 4809658843, "clips": 11492, "clip_bytes": 876051238}
PACKAGE_KEY_PREFIX = "transfer/%s/packages/" % TRANSFER_ID
PARALLEL = 2
RESERVE_BYTES = 2 * 1024 ** 3
PERMANENT_FAILURE = 3  # systemd: no automatic restart


class Permanent(Exception):
    """Stop without retry (conflict, manifest mismatch, unsafe path)."""


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_rel(path, prefixes):
    """Relative archive path; rejects absolute, '..', empty or foreign roots."""
    if not isinstance(path, str) or not path or path.startswith("/") or "\\" in path or "\x00" in path:
        raise Permanent("unsafe_path")
    norm = posixpath.normpath(path)
    if norm != path or norm.startswith("..") or "/../" in "/" + norm + "/":
        raise Permanent("unsafe_path")
    if not any(norm.startswith(p) for p in prefixes):
        raise Permanent("path_outside_transfer")
    return norm


def finalize(tmp, target, sha):
    """Move a verified file into place without ever overwriting."""
    os.makedirs(os.path.dirname(target), exist_ok=True)
    try:
        os.link(tmp, target)
    except FileExistsError:
        if sha256_file(target) != sha:
            raise Permanent("existing_file_differs")
    os.unlink(tmp)
    os.chmod(target, 0o444)


class Brain:
    def __init__(self, env_file):
        cfg = {}
        with open(env_file, encoding="utf-8") as f:
            for line in f:
                k, sep, v = line.strip().partition("=")
                if sep and k in ("BRAIN_URL", "WORKER_API_TOKEN", "WORKER_API_TOKEN_V2"):
                    cfg[k] = v.strip().strip('"').strip("'")
        self.base = cfg.get("BRAIN_URL", "").rstrip("/")
        self.token = cfg.get("WORKER_API_TOKEN_V2") or cfg.get("WORKER_API_TOKEN")
        if not self.base.startswith("https://") or not self.token:
            raise Permanent("worker_config_missing")

    def call(self, body, timeout=120):
        req = urllib.request.Request(self.base + "/api/public/worker/audio-archive-transfer",
                                     data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": "Bearer " + self.token,
                                              "Content-Type": "application/json",
                                              "User-Agent": "kylo-audio-archive/1"})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return r.read()
            except urllib.error.HTTPError as e:
                if e.code in (400, 401):
                    raise Permanent("brain_rejected_%d" % e.code)
                err = "brain_http_%d" % e.code
            except (urllib.error.URLError, OSError):
                err = "brain_unreachable"
            time.sleep(10 * (attempt + 1))
        raise RuntimeError(err)

    def manifest(self, part):
        return self.call({"op": "manifest", "transfer_id": TRANSFER_ID, "part": part})

    def sign(self, keys):
        data = json.loads(self.call({"op": "sign", "transfer_id": TRANSFER_ID, "keys": keys}))
        if data.get("missing"):
            raise Permanent("source_missing:%d" % len(data["missing"]))
        return data.get("urls", {})


def download(url_for, key, size, sha, part_path):
    """Resumable GET with Range; re-requests a link when it expires."""
    os.makedirs(os.path.dirname(part_path), exist_ok=True)
    for attempt in range(6):
        have = os.path.getsize(part_path) if os.path.exists(part_path) else 0
        if have > size:
            os.unlink(part_path)
            have = 0
        if have < size:
            req = urllib.request.Request(url_for(key, attempt > 0), headers={"User-Agent": "kylo-audio-archive/1"})
            if have:
                req.add_header("Range", "bytes=%d-" % have)
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    if have and r.status != 206:
                        have = 0
                        mode = "wb"
                    else:
                        mode = "ab" if have else "wb"
                    with open(part_path, mode) as f:
                        while True:
                            chunk = r.read(1 << 20)
                            if not chunk:
                                break
                            f.write(chunk)
                            if f.tell() > size:
                                break
            except (urllib.error.URLError, OSError):
                time.sleep(5 * (attempt + 1))
                continue
        if os.path.getsize(part_path) == size and sha256_file(part_path) == sha:
            return
        if os.path.getsize(part_path) >= size:
            os.unlink(part_path)  # wrong content: start this file again
    raise RuntimeError("download_failed")


def is_symlink(info):
    return stat.S_ISLNK(info.external_attr >> 16)


def extract_package(zip_path, inner, root, tmp_dir):
    """Extract only the manifest-listed members, verifying each one."""
    expected = {i["path"]: i for i in inner}
    with zipfile.ZipFile(zip_path) as z:
        members = [m for m in z.infolist() if not m.is_dir()]
        names = [m.filename for m in members]
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise Permanent("zip_member_list_differs")
        for m in members:
            e = expected[m.filename]
            if is_symlink(m) or m.flag_bits & 0x1 or m.file_size != e["bytes"]:
                raise Permanent("zip_member_unsafe")
            safe_rel(m.filename, ("",))
            target_rel = safe_rel(e["target_path"], ("releases/%s/" % TRANSFER_ID,))
            target = os.path.join(root, target_rel)
            if os.path.exists(target) and os.path.getsize(target) == e["bytes"]:
                if sha256_file(target) == e["sha256"]:
                    continue
                raise Permanent("existing_file_differs")
            tmp = os.path.join(tmp_dir, "x-" + hashlib.sha256(target_rel.encode()).hexdigest())
            h = hashlib.sha256()
            written = 0
            with z.open(m) as src, open(tmp, "wb") as dst:
                for chunk in iter(lambda: src.read(1 << 20), b""):
                    written += len(chunk)
                    if written > e["bytes"]:
                        raise Permanent("zip_member_too_large")
                    h.update(chunk)
                    dst.write(chunk)
            if written != e["bytes"] or h.hexdigest() != e["sha256"]:
                os.unlink(tmp)
                raise Permanent("zip_member_checksum_differs")
            finalize(tmp, target, e["sha256"])


def decode_ok(path):
    try:
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "null", "-"],
                           capture_output=True, timeout=300, check=False)
        return r.returncode == 0 and not r.stderr.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None


class Receiver:
    def __init__(self, archive_root, state_dir, brain):
        self.root = os.path.join(archive_root, "audio")
        self.incoming = os.path.join(archive_root, ".audio-incoming", TRANSFER_ID)
        self.release = os.path.join(self.root, "releases", TRANSFER_ID)
        self.state_dir = state_dir
        self.brain = brain
        self.status = {"transfer_id": TRANSFER_ID, "started_at": now(), "phase": "start"}
        self.lock = threading.Lock()
        self.links = {}

    def save_status(self, **kw):
        with self.lock:
            self.status.update(kw, updated_at=now())
            path = os.path.join(self.state_dir, "status.json")
            with open(path + ".tmp", "w") as f:
                json.dump(self.status, f, indent=1)
            os.replace(path + ".tmp", path)

    def receipt_path(self):
        return os.path.join(self.release, "receipts", "transfer-receipt.json")

    def load_manifests(self):
        out = {}
        for part, (size, sha) in MANIFEST_PINS.items():
            local = os.path.join(self.incoming, "manifests", part + ".json")
            if not (os.path.exists(local) and sha256_file(local) == sha):
                data = self.brain.manifest(part)
                if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
                    raise Permanent("manifest_checksum_differs:" + part)
                os.makedirs(os.path.dirname(local), exist_ok=True)
                with open(local + ".tmp", "wb") as f:
                    f.write(data)
                os.replace(local + ".tmp", local)
            with open(local, encoding="utf-8") as f:
                out[part] = json.load(f)
        return out

    @staticmethod
    def plan(m):
        s, p, c = m["summary"], m["packages"], m["clips"]
        if not (s["transfer_id"] == p["transfer_id"] == c["transfer_id"] == TRANSFER_ID):
            raise Permanent("manifest_transfer_id_differs")
        inner = {x["file_name"]: x for x in p["packages"]}
        packages = []
        for e in s["packages"]:
            name = e["file_name"]
            if "/" in name or not name.endswith(".zip") or inner.get(name, {}).get("sha256") != e["sha256"]:
                raise Permanent("manifest_package_inconsistent")
            files = inner[name]["inner_files"]
            if len(files) != e["inner_file_count"] or sum(f["bytes"] for f in files) != e["inner_bytes"]:
                raise Permanent("manifest_package_inconsistent")
            packages.append({"key": PACKAGE_KEY_PREFIX + name, "bytes": e["bytes"], "sha256": e["sha256"],
                             "category": e["category"], "inner": files,
                             "target": safe_rel(e["target_path"], ("packages/%s/" % TRANSFER_ID,))})
        clips = [{"key": o["key"], "bytes": o["bytes"], "sha256": o["sha256"], "module": o.get("module"),
                  "target": safe_rel(o["target_path"], ("releases/%s/audio-bank/" % TRANSFER_ID,))}
                 for o in c["objects"]]
        totals = {"packages": len(packages), "package_bytes": sum(x["bytes"] for x in packages),
                  "inner_files": sum(len(x["inner"]) for x in packages),
                  "inner_bytes": sum(f["bytes"] for x in packages for f in x["inner"]),
                  "clips": len(clips), "clip_bytes": sum(x["bytes"] for x in clips)}
        if totals != EXPECTED:
            raise Permanent("manifest_totals_differ")
        targets = [x["target"] for x in packages + clips] + [f["target_path"] for x in packages for f in x["inner"]]
        if len(targets) != len(set(targets)):
            raise Permanent("manifest_target_collision")
        return packages, clips

    def url_for(self, key, renew):
        with self.lock:
            entry = self.links.get(key)
        if renew or not entry or entry[1] < time.time():
            urls = self.brain.sign([key])
            entry = (urls[key], time.time() + 3000)
            with self.lock:
                self.links[key] = entry
        return entry[0]

    def presign(self, items):
        for i in range(0, len(items), 100):
            batch = [x["key"] for x in items[i:i + 100]]
            urls = self.brain.sign(batch)
            with self.lock:
                for k in batch:
                    self.links[k] = (urls[k], time.time() + 3000)

    def fetch_one(self, item):
        target = os.path.join(self.root, item["target"])
        if os.path.exists(target):
            if os.path.getsize(target) == item["bytes"] and sha256_file(target) == item["sha256"]:
                return item["bytes"], False
            raise Permanent("existing_file_differs")
        part = os.path.join(self.incoming, "parts", hashlib.sha256(item["target"].encode()).hexdigest() + ".part")
        download(self.url_for, item["key"], item["bytes"], item["sha256"], part)
        finalize(part, target, item["sha256"])
        return item["bytes"], True

    def fetch_all(self, items, label):
        done = 0
        pending = [x for x in items if not os.path.exists(os.path.join(self.root, x["target"]))]
        for i in range(0, len(pending), 200):
            chunk = pending[i:i + 200]
            self.presign(chunk)
            with concurrent.futures.ThreadPoolExecutor(PARALLEL) as pool:
                for _ in pool.map(self.fetch_one, chunk):
                    done += 1
            self.save_status(phase="download_" + label, **{label + "_new": done, label + "_pending": len(pending) - i - len(chunk)})
        for x in items:  # final verification of every file, new and old
            self.fetch_one(x)

    def check_space(self, packages, clips):
        need = 0
        for x in packages:
            if not os.path.exists(os.path.join(self.root, x["target"])):
                need += x["bytes"]
            need += sum(f["bytes"] for f in x["inner"] if not os.path.exists(os.path.join(self.root, f["target_path"])))
        need += sum(x["bytes"] for x in clips if not os.path.exists(os.path.join(self.root, x["target"])))
        free = shutil.disk_usage(self.incoming).free
        self.save_status(space_needed_bytes=need, space_free_bytes=free)
        if free < need + RESERVE_BYTES:
            raise Permanent("not_enough_disk_space")

    def run(self):
        if os.path.exists(self.receipt_path()):
            self.save_status(phase="completed_earlier")
            return
        os.makedirs(os.path.join(self.incoming, "tmp"), exist_ok=True)
        self.save_status(phase="manifest")
        manifests = self.load_manifests()
        packages, clips = self.plan(manifests)
        self.check_space(packages, clips)
        self.fetch_all(packages, "packages")
        for n, pkg in enumerate(packages, 1):
            extract_package(os.path.join(self.root, pkg["target"]), pkg["inner"], self.root,
                            os.path.join(self.incoming, "tmp"))
            self.save_status(phase="extract", packages_extracted=n)
        self.fetch_all(clips, "clips")
        self.save_status(phase="decode_check")
        mp3 = [x["target"] for x in clips if x["target"].lower().endswith(".mp3")] + \
              [f["target_path"] for p in packages for f in p["inner"] if f["target_path"].lower().endswith(".mp3")]
        bad, unknown = [], 0
        with concurrent.futures.ThreadPoolExecutor(PARALLEL) as pool:
            for path, ok in zip(mp3, pool.map(lambda r: decode_ok(os.path.join(self.root, r)), mp3)):
                if ok is None:
                    unknown += 1
                elif not ok:
                    bad.append(path)
        self.write_receipt(manifests, packages, clips, len(mp3), bad, unknown)

    def write_receipt(self, manifests, packages, clips, mp3_count, bad, unknown):
        mdir = os.path.join(self.release, "manifests")
        for part in MANIFEST_PINS:
            src = os.path.join(self.incoming, "manifests", part + ".json")
            tmp = src + ".copy"
            shutil.copyfile(src, tmp)
            finalize(tmp, os.path.join(mdir, part + ".json"), MANIFEST_PINS[part][1])
        cats = {}
        for p in packages:
            c = cats.setdefault(p["category"], {"packages": 0, "package_bytes": 0, "inner_files": 0, "inner_bytes": 0})
            c["packages"] += 1
            c["package_bytes"] += p["bytes"]
            c["inner_files"] += len(p["inner"])
            c["inner_bytes"] += sum(f["bytes"] for f in p["inner"])
        receipt = {"transfer_id": TRANSFER_ID, "completed_at": now(), "verified": "size+sha256 for every file",
                   "totals": EXPECTED, "categories": cats,
                   "audio_bank": {"files": len(clips), "bytes": sum(x["bytes"] for x in clips)},
                   "mp3_decode_check": {"checked": mp3_count, "failed": len(bad), "not_checked": unknown,
                                        "failed_examples": bad[:50]},
                   "cloud_sources_deleted": False, "overwrites": 0}
        path = self.receipt_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = os.path.join(self.incoming, "receipt.tmp")
        with open(tmp, "w") as f:
            json.dump(receipt, f, indent=1)
        finalize(tmp, path, sha256_file(tmp))
        self.save_status(phase="completed", receipt=receipt)


def main():
    archive_root = os.environ.get("ARCHIVE_ROOT", "/var/brain/archive")
    state_dir = os.environ.get("STATE_DIR", "/var/lib/kylo-audio-archive")
    os.makedirs(state_dir, exist_ok=True)
    lock = open(os.path.join(state_dir, "lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("already running")
        return 0
    receiver = None
    try:
        receiver = Receiver(archive_root, state_dir, Brain(os.environ.get("WORKER_ENV_FILE", "/home/kylo/kylo-worker/worker/.env")))
        receiver.run()
        return 0
    except Permanent as e:
        if receiver:
            receiver.save_status(phase="stopped", error=str(e)[:120])
        print("stopped: " + str(e)[:120])
        return PERMANENT_FAILURE
    except Exception as e:  # retried by systemd; only the class name is logged
        code = str(e) if isinstance(e, RuntimeError) else type(e).__name__
        if receiver:
            receiver.save_status(phase="retrying", error=code[:120])
        print("retry: " + code[:120])
        return 1


if __name__ == "__main__":
    sys.exit(main())
