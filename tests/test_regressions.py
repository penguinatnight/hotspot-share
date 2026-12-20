import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from hotspot_share.auth import AuthManager
from hotspot_share.devices import resolve_device_name, save_device_name, load_saved_devices
from hotspot_share.hotspot import split_nmcli_terse
from hotspot_share.qr import generate_qr_matrix, get_terminal_qr
from hotspot_share.server import ThreadedHTTPServer, HotspotHandler, BeamTracker
from hotspot_share.transfers import TransferTracker


class TestRegressions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.mkdtemp(prefix="hotspot_reg_test_")
        cls.shared_path = Path(cls.temp_dir) / "shared"
        cls.shared_path.mkdir(parents=True, exist_ok=True)
        HotspotHandler.shared_dir = cls.shared_path
        HotspotHandler.primary_ip = "127.0.0.1"

        for p in range(20010, 20030):
            try:
                cls.server = ThreadedHTTPServer(("127.0.0.1", p), HotspotHandler)
                cls.port = p
                break
            except OSError:
                continue

        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.temp_dir, ignore_errors=True)

    def setUp(self):
        AuthManager.disable_pin_auth()
        BeamTracker.beams.clear()
        BeamTracker.dismissed.clear()

    def test_qr_format_info_matches_iso18004(self):
        for ec, expected in [("L", 0x77C4), ("M", 0x5412)]:
            m = generate_qr_matrix("http://10.42.0.1:8990", version=2, ec_level=ec)
            size = len(m)
            # Timing patterns at row 6 / col 6 must remain alternating (1,0,1,0...)
            self.assertEqual(m[6][8], 1)
            self.assertEqual(m[8][6], 1)
            # Extract Copy 1 around top-left finder
            copy1_coords = [
                (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5),
                (8, 7), (8, 8), (7, 8),
                (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8),
            ]
            copy1 = 0
            for r, c in copy1_coords:
                copy1 = (copy1 << 1) | m[r][c]
            self.assertEqual(copy1, expected, f"QR copy 1 mismatch for EC={ec}")
            # Extract Copy 2 split strip
            copy2 = 0
            for i in range(15):
                r, c = (size - 1 - i, 8) if i < 7 else (8, size - 15 + i)
                copy2 = (copy2 << 1) | m[r][c]
            self.assertEqual(copy2, expected, f"QR copy 2 mismatch for EC={ec}")

    def test_terminal_qr_half_block_colors(self):
        out = get_terminal_qr("HELLO", indent=0, ec_level="L")
        # Both half-blocks should use dark-on-light (30;47), never inverted (37;40)
        self.assertNotIn("\033[37;40m", out)
        self.assertIn("\033[30;47m", out)

    def test_auth_configure_disconnect_does_not_deadlock(self):
        AuthManager.enable_pin_auth("12345678")
        result = {}

        def call():
            req = urllib.request.Request(
                f"{self.base_url}/api/auth/configure",
                data=json.dumps({"action": "disconnect"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=3) as resp:
                result["status"] = resp.status
                result["body"] = json.loads(resp.read().decode("utf-8"))

        t = threading.Thread(target=call, daemon=True)
        t.start()
        t.join(timeout=3.0)
        self.assertFalse(t.is_alive(), "/api/auth/configure disconnect deadlocked!")
        self.assertEqual(result.get("status"), 200)
        self.assertTrue(result["body"].get("disconnected"))
        self.assertNotEqual(result["body"].get("pin_code"), "12345678")

    def test_suffix_range_header(self):
        f = self.shared_path / "suffix.bin"
        f.write_bytes(b"0123456789")
        req = urllib.request.Request(f"{self.base_url}/api/download?path=suffix.bin")
        req.add_header("Range", "bytes=-4")
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 206)
            self.assertEqual(resp.headers.get("Content-Range"), "bytes 6-9/10")
            self.assertEqual(resp.read(), b"6789")

    def test_ipv6_host_header_accepted(self):
        req = urllib.request.Request(f"{self.base_url}/api/status")
        req.add_header("Host", f"[::1]:{self.port}")
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 200)

    def test_non_dict_json_rejected_cleanly(self):
        req = urllib.request.Request(
            f"{self.base_url}/api/auth/verify",
            data=b"[1, 2, 3]",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 400)

    def test_nmcli_terse_colon_unescape(self):
        self.assertEqual(
            split_nmcli_terse(r"My\:WiFi\\Home:802-11-wireless:wlan0"),
            [r"My:WiFi\Home", "802-11-wireless", "wlan0"],
        )

    def test_device_model_with_digits_preserved(self):
        self.assertEqual(resolve_device_name("Moto G24", "", "", "192.0.2.10"), "Moto G24")
        self.assertEqual(resolve_device_name("Nokia 225", "", "", "192.0.2.11"), "Nokia 225")

    def test_devices_cache_tracks_config_path(self):
        old_xdg = os.environ.get("XDG_CONFIG_HOME")
        dir_a = tempfile.mkdtemp(prefix="hs_cfg_a_")
        dir_b = tempfile.mkdtemp(prefix="hs_cfg_b_")
        try:
            os.environ["XDG_CONFIG_HOME"] = dir_a
            save_device_name("192.0.2.5", "Phone A")
            self.assertEqual(load_saved_devices().get("192.0.2.5"), "Phone A")
            os.environ["XDG_CONFIG_HOME"] = dir_b
            self.assertIsNone(load_saved_devices().get("192.0.2.5"))
        finally:
            if old_xdg is None:
                os.environ.pop("XDG_CONFIG_HOME", None)
            else:
                os.environ["XDG_CONFIG_HOME"] = old_xdg
            shutil.rmtree(dir_a, ignore_errors=True)
            shutil.rmtree(dir_b, ignore_errors=True)

    def test_transfer_finish_updates_last_update(self):
        tx_id = "tx_stale_finish"
        TransferTracker.start_transfer(tx_id, "a.bin", "a.bin", 100, "192.0.2.1", "Phone")
        with TransferTracker._lock:
            TransferTracker.transfers[tx_id]["last_update"] = time.time() - 120
        TransferTracker.finish_transfer(tx_id, success=True)
        states = {s["id"]: s for s in TransferTracker.get_transfers_state()}
        self.assertIn(tx_id, states)
        self.assertEqual(states[tx_id]["status"], "completed")

    def test_upload_resume_missing_file_returns_409(self):
        req = urllib.request.Request(
            f"{self.base_url}/api/upload?id=tx_miss&name=ghost.bin&offset=50&totalSize=100",
            data=b"x" * 50,
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 409)
        self.assertFalse((self.shared_path / "ghost.bin").exists())

    def test_web_directories_in_sync(self):
        root = Path(__file__).parent.parent
        web_dir = root / "web"
        pkg_web_dir = root / "src" / "hotspot_share" / "web"
        for f in web_dir.iterdir():
            if f.is_file():
                other = pkg_web_dir / f.name
                self.assertTrue(other.exists(), f"Missing {other}")
                self.assertEqual(f.read_bytes(), other.read_bytes(), f"Drift in {f.name}")


if __name__ == "__main__":
    unittest.main()
