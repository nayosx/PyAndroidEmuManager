from __future__ import annotations

import os
import queue
import unittest
from pathlib import Path
from unittest.mock import patch

from services.java_runtime import resolve_windows_java_home
from services.process_runner import ProcessRunner, hidden_subprocess_kwargs


def windows_path(*parts: str) -> str:
    return str(Path(parts[0], *parts[1:]))


def same_path(left: object, right: str) -> bool:
    return str(left).lower() == str(Path(right)).lower()


class JavaRuntimeTests(unittest.TestCase):
    def test_uses_valid_java_home_first(self) -> None:
        java_home = windows_path("C:/Java", "jdk")
        fallback_home = windows_path("C:/Program Files", "Android", "Android Studio", "jbr")
        env = {
            "JAVA_HOME": java_home,
            "ProgramFiles": windows_path("C:/Program Files"),
        }

        with patch("services.java_runtime._has_java", side_effect=lambda path: same_path(path, java_home)):
            status = resolve_windows_java_home(env, system="Windows")

        self.assertEqual(status.java_home, str(Path(java_home)))
        self.assertEqual(status.source, "JAVA_HOME")
        self.assertNotEqual(status.java_home, fallback_home)

    def test_uses_android_studio_jbr_when_java_home_is_missing(self) -> None:
        program_files = windows_path("C:/Program Files")
        java_home = windows_path(program_files, "Android", "Android Studio", "jbr")
        env = {"ProgramFiles": program_files}

        with patch("services.java_runtime._has_java", side_effect=lambda path: same_path(path, java_home)):
            status = resolve_windows_java_home(env, system="Windows")

        self.assertEqual(status.java_home, java_home)
        self.assertEqual(status.source, "android-studio")

    def test_uses_android_studio_jbr_when_java_home_is_invalid(self) -> None:
        program_files = windows_path("C:/Program Files")
        java_home = windows_path(program_files, "Android", "Android Studio", "jbr")
        env = {
            "JAVA_HOME": windows_path("C:/missing-java"),
            "ProgramFiles": program_files,
        }

        with patch("services.java_runtime._has_java", side_effect=lambda path: same_path(path, java_home)):
            status = resolve_windows_java_home(env, system="Windows")

        self.assertEqual(status.java_home, java_home)
        self.assertEqual(status.source, "android-studio")

    def test_reports_missing_when_no_java_home_or_android_studio_jbr_exists(self) -> None:
        env = {"ProgramFiles": windows_path("C:/Program Files")}

        with patch("services.java_runtime._has_java", return_value=False):
            status = resolve_windows_java_home(env, system="Windows")

        self.assertIsNone(status.java_home)
        self.assertEqual(status.source, "missing")

    def test_non_windows_does_not_change_java_home(self) -> None:
        status = resolve_windows_java_home({"JAVA_HOME": "anything"}, system="Darwin")

        self.assertIsNone(status.java_home)
        self.assertEqual(status.source, "not-windows")

    def test_windows_subprocesses_are_hidden(self) -> None:
        with patch("services.process_runner.platform.system", return_value="Windows"):
            kwargs = hidden_subprocess_kwargs()

        self.assertIn("creationflags", kwargs)

    def test_non_windows_subprocesses_do_not_use_creationflags(self) -> None:
        with patch("services.process_runner.platform.system", return_value="Darwin"):
            kwargs = hidden_subprocess_kwargs()

        self.assertEqual(kwargs, {})

    def test_process_runner_prepends_android_studio_java_bin_to_path(self) -> None:
        program_files = windows_path("C:/Program Files")
        java_home = windows_path(program_files, "Android", "Android Studio", "jbr")
        sdk_root = windows_path("C:/Android", "Sdk")
        env = {
            "ProgramFiles": program_files,
            "PATH": "original-path",
        }

        with (
            patch.dict(os.environ, env, clear=True),
            patch("services.process_runner.platform.system", return_value="Windows"),
            patch("services.java_runtime._has_java", side_effect=lambda path: same_path(path, java_home)),
        ):
            output_queue: queue.Queue[str] = queue.Queue()
            built_env = ProcessRunner(sdk_root, output_queue).build_env()

        self.assertEqual(built_env["JAVA_HOME"], java_home)
        self.assertEqual(built_env["PATH"].split(os.pathsep)[0], str(Path(java_home) / "bin"))

    def test_process_runner_removes_invalid_java_home_without_fallback(self) -> None:
        env = {
            "java_home": windows_path("C:/missing-java"),
            "ProgramFiles": windows_path("C:/Program Files"),
            "PATH": "original-path",
        }

        with (
            patch.dict(os.environ, env, clear=True),
            patch("services.process_runner.platform.system", return_value="Windows"),
            patch("services.java_runtime._has_java", return_value=False),
        ):
            output_queue: queue.Queue[str] = queue.Queue()
            built_env = ProcessRunner(windows_path("C:/Android", "Sdk"), output_queue).build_env()

        self.assertNotIn("JAVA_HOME", built_env)


if __name__ == "__main__":
    unittest.main()
