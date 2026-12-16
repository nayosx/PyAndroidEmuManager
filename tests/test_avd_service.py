from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch

from services.avd_service import AvdService


def windows_path(*parts: str) -> str:
    return str(Path(parts[0], *parts[1:]))


class FakeRunner:
    def __init__(self, sdk_root: str):
        self.sdk_root = sdk_root
        self.cmd: list[str] | None = None
        self.title: str | None = None
        self.cwd: str | None = None

    def run_async(self, cmd: list[str], title: str, cwd: str | None = None):
        self.cmd = cmd
        self.title = title
        self.cwd = cwd
        return object()


class AvdServiceLaunchTests(unittest.TestCase):
    def test_windows_launch_passes_adb_path_to_emulator(self) -> None:
        sdk_root = windows_path("C:/Android", "Sdk")
        emulator_bin = windows_path(sdk_root, "emulator", "emulator.exe")
        adb_bin = windows_path(sdk_root, "platform-tools", "adb.exe")
        runner = FakeRunner(sdk_root)

        with patch("services.avd_service.platform.system", return_value="Windows"):
            AvdService(runner).launch_emulator("Pixel_API_33", emulator_bin=emulator_bin)

        self.assertIsNotNone(runner.cmd)
        self.assertIn("-adb-path", runner.cmd)
        self.assertEqual(runner.cmd[runner.cmd.index("-adb-path") + 1], adb_bin)

    def test_non_windows_launch_keeps_default_adb_resolution(self) -> None:
        sdk_root = "/Users/dev/Library/Android/sdk"
        emulator_bin = f"{sdk_root}/emulator/emulator"
        runner = FakeRunner(sdk_root)

        with patch("services.avd_service.platform.system", return_value="Darwin"):
            AvdService(runner).launch_emulator("Pixel_API_33", emulator_bin=emulator_bin)

        self.assertIsNotNone(runner.cmd)
        self.assertNotIn("-adb-path", runner.cmd)


if __name__ == "__main__":
    unittest.main()
