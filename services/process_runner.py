from __future__ import annotations

import os
import platform
import queue
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path

from services.java_runtime import resolve_windows_java_home
from services.sdk_paths import AndroidSdkPaths


def hidden_subprocess_kwargs(new_process_group: bool = False) -> dict[str, int]:
    if platform.system() != "Windows":
        return {}

    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if new_process_group:
        flags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return {"creationflags": flags}


class StreamReader(threading.Thread):
    def __init__(self, pipe, output_queue: queue.Queue[str], prefix: str = ""):
        super().__init__(daemon=True)
        self.pipe = pipe
        self.output_queue = output_queue
        self.prefix = prefix

    def run(self) -> None:
        try:
            for line in iter(self.pipe.readline, ""):
                if not line:
                    break
                self.output_queue.put(f"{self.prefix}{line}")
        except Exception as exc:
            self.output_queue.put(f"[reader-error] {exc}\n")
        finally:
            try:
                self.pipe.close()
            except Exception:
                pass


class ProcessRunner:
    def __init__(self, sdk_root: str, output_queue: queue.Queue[str]):
        self.sdk_root = sdk_root
        self.output_queue = output_queue
        self._last_java_runtime_detail = ""

    def set_sdk_root(self, sdk_root: str) -> None:
        self.sdk_root = sdk_root

    @staticmethod
    def _set_env_value(env: dict[str, str], key: str, value: str) -> None:
        ProcessRunner._pop_env_value(env, key)
        env[key] = value

    @staticmethod
    def _pop_env_value(env: dict[str, str], key: str) -> None:
        key_lower = key.lower()
        for env_key in list(env):
            if env_key.lower() == key_lower:
                env.pop(env_key, None)

    def build_env(self) -> dict[str, str]:
        env = os.environ.copy()
        sdk_root = self.sdk_root.strip()
        paths = AndroidSdkPaths(sdk_root)
        java_status = resolve_windows_java_home(env, platform.system())

        env["ANDROID_SDK_ROOT"] = sdk_root
        env["ANDROID_HOME"] = sdk_root

        prepend_paths = [
            paths.emulator_dir(),
            paths.platform_tools_dir(),
            paths.cmdline_tools_dir(),
        ]

        if java_status.java_home:
            self._set_env_value(env, "JAVA_HOME", java_status.java_home)
            prepend_paths.insert(0, str(Path(java_status.java_home) / "bin"))
        elif java_status.source == "missing":
            self._pop_env_value(env, "JAVA_HOME")

        self._log_java_runtime_status(java_status.source, java_status.java_home, java_status.detail)
        env["PATH"] = os.pathsep.join(prepend_paths + [env.get("PATH", "")])
        return env

    def _log_java_runtime_status(self, source: str, java_home: str | None, detail: str) -> None:
        if source == "android-studio" and java_home:
            message = f"[java] JAVA_HOME usando Android Studio JBR: {java_home}\n"
        elif source == "missing":
            message = f"[java] JAVA_HOME no configurado y Android Studio JBR no detectado. {detail}\n"
        else:
            return

        if message != self._last_java_runtime_detail:
            self.output_queue.put(message)
            self._last_java_runtime_detail = message

    def run_sync(self, cmd: list[str], title: str) -> tuple[int, str]:
        try:
            self.output_queue.put(f"\n[{title}] Ejecutando: {' '.join(cmd)}\n")
            proc = subprocess.run(
                cmd,
                env=self.build_env(),
                capture_output=True,
                text=True,
                check=False,
                shell=False,
                **hidden_subprocess_kwargs(),
            )
            output = (proc.stdout or "") + (proc.stderr or "")
            if output:
                self.output_queue.put(output + ("" if output.endswith("\n") else "\n"))
            self.output_queue.put(f"[{title}] exit={proc.returncode}\n")
            return proc.returncode, output
        except Exception as exc:
            msg = f"[{title}] error: {exc}\n"
            self.output_queue.put(msg)
            return 1, msg

    def run_async(
        self,
        cmd: list[str],
        title: str,
        cwd: str | None = None,
        stdin_text: str | None = None,
        on_exit: Callable[[int], None] | None = None,
    ) -> subprocess.Popen | None:
        try:
            self.output_queue.put(f"\n[{title}] Ejecutando: {' '.join(cmd)}\n")
            if cwd:
                self.output_queue.put(f"[{title}] cwd={cwd}\n")

            proc = subprocess.Popen(
                cmd,
                env=self.build_env(),
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
                text=True,
                bufsize=1,
                shell=False,
                **hidden_subprocess_kwargs(new_process_group=True),
            )

            if stdin_text is not None and proc.stdin:
                proc.stdin.write(stdin_text)
                proc.stdin.flush()
                proc.stdin.close()

            if proc.stdout:
                StreamReader(proc.stdout, self.output_queue, prefix=f"[{title}] ").start()

            def waiter() -> None:
                code = proc.wait()
                self.output_queue.put(f"[{title}] exit={code}\n")
                if on_exit:
                    on_exit(code)

            threading.Thread(target=waiter, daemon=True).start()
            return proc
        except Exception as exc:
            self.output_queue.put(f"[{title}] error: {exc}\n")
            return None
