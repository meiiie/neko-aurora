import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import iphone


class InstallKitTests(unittest.TestCase):
    def setUp(self):
        output = patch("builtins.print")
        output.start()
        self.addCleanup(output.stop)

    def test_only_cabled_devices_are_eligible(self):
        devices = [{"serial": "phone-a", "connection_type": "Network"}]
        self.assertIsNone(iphone.select_usb(devices))
        devices.extend([{"serial": "phone-a", "connection_type": "USB"}] * 2)
        self.assertEqual(iphone.select_usb(devices), "phone-a")
        devices.append({"serial": "phone-b", "connection_type": "USB"})
        with patch("builtins.input", return_value="2"):
            self.assertEqual(iphone.select_usb(devices), "phone-b")
        with patch("builtins.input", return_value=""):
            with self.assertRaises(ValueError):
                iphone.select_usb(devices)

    def test_usb_and_signer_confirmation_resume_one_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            ipa = folder / "NekoAurora.ipa"
            replies = [[], [{"serial": "owner-phone", "connection_type": "USB"}],
                       {"authenticated": False}, {"authenticated": False}, {"authenticated": True}]
            runs = []
            def invoke(argv, **kwargs):
                runs.append(argv)
                if "--json" in argv:
                    return Mock(stdout=json.dumps(replies.pop(0)).encode())
                return Mock(returncode=0)
            with patch.object(iphone.sys, "platform", "win32"), patch.object(iphone, "signer_dir", return_value=folder), \
                    patch.object(iphone.subprocess, "run", side_effect=invoke), patch.object(iphone.subprocess, "Popen") as gui, \
                    patch.object(iphone.time, "sleep"):
                iphone.install(ipa)
            gui.assert_called_once()
            self.assertEqual(len(replies), 0)
            self.assertEqual([c[c.index("sideload"):] for c in runs if "sideload" in c], [
                ["sideload", str(ipa), "--udid", "owner-phone", "--connection", "usb"]])


if __name__ == "__main__":
    unittest.main()
