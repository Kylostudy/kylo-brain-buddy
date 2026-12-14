import hashlib, http.server, io, json, os, tempfile, threading, unittest, zipfile, importlib.util
spec = importlib.util.spec_from_file_location("receive", os.path.join(os.path.dirname(__file__), "receive.py"))
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
T = R.TRANSFER_ID
sha = lambda b: hashlib.sha256(b).hexdigest()


class Handler(http.server.BaseHTTPRequestHandler):
    files = {}
    def log_message(self, *a): pass
    def do_GET(self):
        data = self.files[self.path[1:]]
        rng = self.headers.get("Range")
        start = int(rng[6:-1]) if rng else 0
        self.send_response(206 if rng else 200); self.end_headers(); self.wfile.write(data[start:])


class FakeBrain:
    def __init__(self, port, manifests): self.port, self.m = port, manifests
    def manifest(self, part): return self.m[part]
    def sign(self, keys): return {k: "http://127.0.0.1:%d/%s" % (self.port, k) for k in keys}


def build(zip_members, clip):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in zip_members.items(): z.writestr(n, d)
    zb = buf.getvalue()
    inner = [{"path": n, "bytes": len(d), "sha256": sha(d), "target_path": "releases/%s/cat/p/%s" % (T, n)} for n, d in zip_members.items()]
    summary = {"transfer_id": T, "packages": [{"file_name": "p.zip", "category": "cat", "bytes": len(zb), "sha256": sha(zb),
               "target_path": "packages/%s/p.zip" % T, "inner_file_count": len(inner), "inner_bytes": sum(i["bytes"] for i in inner)}]}
    packages = {"transfer_id": T, "packages": [{"file_name": "p.zip", "sha256": sha(zb), "inner_files": inner}]}
    clips = {"transfer_id": T, "objects": [{"key": "m/c.mp3", "bytes": len(clip), "sha256": sha(clip), "module": "m",
             "target_path": "releases/%s/audio-bank/m/c.mp3" % T}]}
    m = {k: json.dumps(v).encode() for k, v in (("summary", summary), ("packages", packages), ("clips", clips))}
    return zb, m, {"packages": 1, "package_bytes": len(zb), "inner_files": len(inner),
                   "inner_bytes": sum(i["bytes"] for i in inner), "clips": 1, "clip_bytes": len(clip)}


class ReceiveTest(unittest.TestCase):
    def setUp(self):
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.tmp = tempfile.mkdtemp()
        R.decode_ok = lambda p: True
        R.RESERVE_BYTES = 0

    def tearDown(self): self.srv.shutdown()

    def receiver(self, members, clip):
        zb, m, exp = build(members, clip)
        Handler.files = {R.PACKAGE_KEY_PREFIX + "p.zip": zb, "m/c.mp3": clip}
        R.MANIFEST_PINS = {k: (len(v), sha(v)) for k, v in m.items()}
        R.EXPECTED = exp
        st = os.path.join(self.tmp, "state"); os.makedirs(st, exist_ok=True)
        return R.Receiver(self.tmp, st, FakeBrain(self.srv.server_port, m))

    def test_full_transfer_verified_and_receipt(self):
        r = self.receiver({"a/x.mp3": b"abc" * 100, "README.md": b"hi"}, b"clipdata")
        r.run()
        root = os.path.join(self.tmp, "audio")
        self.assertEqual(open(os.path.join(root, "releases", T, "cat/p/a/x.mp3"), "rb").read(), b"abc" * 100)
        self.assertEqual(open(os.path.join(root, "releases", T, "audio-bank/m/c.mp3"), "rb").read(), b"clipdata")
        rec = json.load(open(r.receipt_path()))
        self.assertEqual(rec["mp3_decode_check"]["checked"], 2)
        r.run()  # second run is a no-op
        self.assertEqual(json.load(open(os.path.join(self.tmp, "state/status.json")))["phase"], "completed_earlier")

    def test_existing_different_file_is_never_overwritten(self):
        r = self.receiver({"x.mp3": b"new"}, b"clip")
        t = os.path.join(self.tmp, "audio/releases", T, "audio-bank/m/c.mp3")
        os.makedirs(os.path.dirname(t)); open(t, "wb").write(b"OLD!")
        with self.assertRaises(R.Permanent): r.run()
        self.assertEqual(open(t, "rb").read(), b"OLD!")

    def test_manifest_hash_mismatch_stops(self):
        r = self.receiver({"x.mp3": b"1"}, b"c")
        R.MANIFEST_PINS["clips"] = (1, "0" * 64)
        with self.assertRaises(R.Permanent): r.run()

    def test_zip_with_unlisted_member_rejected(self):
        r = self.receiver({"x.mp3": b"1"}, b"c")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z: z.writestr("x.mp3", b"1"); z.writestr("evil.sh", b"rm")
        with self.assertRaises(R.Permanent):
            p = os.path.join(self.tmp, "z.zip"); open(p, "wb").write(buf.getvalue())
            R.extract_package(p, [{"path": "x.mp3", "bytes": 1, "sha256": sha(b"1"), "target_path": "releases/%s/c/x.mp3" % T}], self.tmp, self.tmp)

    def test_unsafe_paths_rejected(self):
        for bad in ("../x", "/etc/x", "releases/%s/../../x" % T, "other/x"):
            with self.assertRaises(R.Permanent): R.safe_rel(bad, ("releases/%s/" % T,))

    def test_resume_from_partial(self):
        r = self.receiver({"x.mp3": b"1"}, b"0123456789")
        part = os.path.join(self.tmp, "p.part"); open(part, "wb").write(b"01234")
        R.download(lambda k, renew: "http://127.0.0.1:%d/m/c.mp3" % self.srv.server_port, "m/c.mp3", 10, sha(b"0123456789"), part)
        self.assertEqual(open(part, "rb").read(), b"0123456789")


if __name__ == "__main__":
    unittest.main()
