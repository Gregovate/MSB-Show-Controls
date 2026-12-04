"""Exercise the installed HTTP routes, SD selection, and backup publication on a test LAN."""
import hashlib
import importlib.util
import json
import struct
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("backup", ROOT/"ha/custom_components/msb_counter_backup/backup.py")
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


def marker(seq):
    words = [0]*80
    words[:3] = [0x4d53424a, seq, 2]
    words[16] = 7
    h = 2166136261
    for b in struct.pack("<76I", *words[:76]):
        h = ((h ^ b) * 16777619) & 0xffffffff
    words[76:78] = [h, 0x434d4954]
    return struct.pack("<80I", *words)


class CounterServer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        s = self.server
        url = urlsplit(self.path)
        params = parse_qs(url.query)
        s.requests.append((url.path, params))
        code = 200
        if url.path == "/storageStatus":
            data = json.dumps(dict(device="esp"+s.device+"Counter", seasonFolder=s.season,
                                   sdAvailable=True, countsReady=True, daily=0, show=s.show)).encode()
        elif url.path == "/occupancyJournal":
            data = json.dumps(dict(floor=12, device="esp"+s.device+"Counter")).encode()
        elif url.path == "/changeDirectory":
            s.directory = params["dir"][0]
            if s.directory not in ("/", s.season):
                code = 404
            data = f"Changed directory to {s.directory}".encode()
        elif url.path == "/listFiles":
            head = f"Files in {s.directory}:\nName\tSize (bytes)\tLast Write\n"
            dirs = (["2025","2026-TEST","System Volume Information"] if s.directory == "/" else ["TrafficJournal"])
            listing = "".join(f"{d}/\t(folder)\t-\n" for d in dirs)
            for name, content in s.files.items():
                parent, leaf = name.rsplit("/", 1)
                if (parent or "/") == s.directory:
                    listing += f"{leaf}\t{len(content)}\t2026-12-03 23:59\n"
            data = (head + listing).encode()
        elif url.path == "/download":
            path = s.directory.rstrip("/") + "/" + params["filename"][0]
            data = s.files.get(path, b"")
            if path not in s.files:
                code = 404
            if path == s.fault:
                data = data[:-1]
            if path == s.crossing:
                s.show += 1
        else:
            code, data = 404, b""
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class SeasonBackup(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.server = HTTPServer(("127.0.0.1", 0), CounterServer)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.configure("Gate")

    def configure(self, device):
        s = self.server
        _, prefix, *required = backup.DEVICES[device]
        s.device, s.season, s.show = device, f"/{prefix}/2026", 4386
        s.directory, s.requests, s.fault, s.crossing = s.season, [], None, None
        s.files = {s.season+"/"+name:b"1234" for name in required + ["ShowSummary.csv","ShowSummaryBuckets.csv"]}
        s.files[s.season+"/"+required[0]] = b"2026-12-03,1,2,3\r\n" * 24000
        s.files[s.season+"/CountState.a"] = bytes(224)
        s.files[s.season+"/ClosedCounts-20261203.bin"] = bytes(224)
        s.files[s.season+"/TrafficJournal/0000000012.bin"] = marker(12)
        for name in backup.ROOT_FILES:
            s.files["/"+name] = b"settings"

    def capture(self, day="2026-12-03"):
        s = self.server
        return backup.capture(s.device, self.folder, day, base=f"http://127.0.0.1:{s.server_port}")

    def test_both_devices_and_dated_retry(self):
        for device in backup.DEVICES:
            self.configure(device)
            s = self.server
            target = self.capture()
            with zipfile.ZipFile(target) as archive:
                manifest = json.loads(archive.read("manifest.json"))
                self.assertEqual(set(manifest["files"]), {"SD"+p for p in s.files})
                for p, data in s.files.items():
                    self.assertEqual(archive.read("SD"+p), data)
                    self.assertEqual(manifest["files"]["SD"+p]["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(s.directory,s.season)
            n = len(s.requests)
            self.assertEqual(self.capture(), target)
            self.assertEqual(len(s.requests),n)
            self.assertTrue(all(args["dir"][0] in ("/",s.season) for route,args in s.requests if route=="/changeDirectory"))
            self.assertEqual(sum(route=="/download" for route,_ in s.requests), len(s.files))

    def test_failed_copy_preserves_success_and_recovers(self):
        target = self.capture()
        previous = target.read_bytes()
        s = self.server
        s.fault = s.season+"/ExitLog.csv"
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.capture("2026-12-04")
        self.assertEqual(target.read_bytes(),previous)
        self.assertEqual(list(self.folder.rglob("*.partial")),[])
        s.fault = None
        self.assertTrue(self.capture("2026-12-04").is_file())
        target.write_bytes(b"damaged local ZIP")
        backup.verify_zip(self.capture(), "Gate", "2026-12-03")

    def test_changing_counts_and_missing_marker(self):
        s = self.server
        s.crossing = s.season+"/ExitLog.csv"
        with self.assertRaisesRegex(ValueError,"status changed"):
            self.capture()
        s.crossing = None
        s.files[s.season+"/TrafficJournal/0000000012.bin"] = bytes(320)
        with self.assertRaisesRegex(ValueError, "marker"):
            self.capture()
        self.assertFalse(list(self.folder.rglob("*.zip")))

    def test_reject_old_season_and_empty_log(self):
        with self.assertRaisesRegex(ValueError, "season"):
            self.capture("2027-01-01")
        self.server.files[self.server.season+"/ExitLog.csv"] = b""
        with self.assertRaisesRegex(ValueError, "empty"):
            self.capture()
