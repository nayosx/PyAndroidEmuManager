from __future__ import annotations

import platform
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class JavaRuntimeStatus:
    java_home: str | None
    source: str
    detail: str


def _has_java(java_home: str | Path) -> bool:
    return (Path(java_home).expanduser() / "bin" / "java.exe").exists()


def _env_get(env: dict[str, str], key: str) -> str | None:
    value = env.get(key)
    if value is not None:
        return value

    key_lower = key.lower()
    for env_key, env_value in env.items():
        if env_key.lower() == key_lower:
            return env_value
    return None


def _android_studio_jbr_candidates(env: dict[str, str]) -> list[Path]:
    candidates: list[Path] = []

    for key in ("ProgramFiles", "ProgramFiles(x86)"):
        value = _env_get(env, key)
        if value:
            base = Path(value) / "Android" / "Android Studio"
            candidates.extend([base / "jbr", base / "jre"])

    local_app_data = _env_get(env, "LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data) / "Programs" / "Android Studio"
        candidates.extend([base / "jbr", base / "jre"])

    unique: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = str(candidate).lower()
        if key not in seen:
            unique.append(candidate)
            seen.add(key)
    return unique


def resolve_windows_java_home(
    env: dict[str, str],
    system: str | None = None,
) -> JavaRuntimeStatus:
    if (system or platform.system()) != "Windows":
        return JavaRuntimeStatus(java_home=None, source="not-windows", detail="No aplica")

    configured = (_env_get(env, "JAVA_HOME") or "").strip()
    if configured and _has_java(configured):
        return JavaRuntimeStatus(java_home=str(Path(configured).expanduser()), source="JAVA_HOME", detail="JAVA_HOME valido")

    for candidate in _android_studio_jbr_candidates(env):
        if _has_java(candidate):
            return JavaRuntimeStatus(
                java_home=str(candidate),
                source="android-studio",
                detail="Android Studio JBR detectado",
            )

    if configured:
        return JavaRuntimeStatus(java_home=None, source="missing", detail=f"JAVA_HOME invalido: {configured}")
    return JavaRuntimeStatus(java_home=None, source="missing", detail="JAVA_HOME no configurado")
