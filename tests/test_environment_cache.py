from __future__ import annotations

import unittest

from services.avd_service import (
    BinaryStatus,
    EnvironmentStatus,
    deserialize_environment_status,
    environment_cache_signature,
    serialize_environment_status,
)


class EnvironmentCacheTests(unittest.TestCase):
    def _status(self) -> EnvironmentStatus:
        emulator = BinaryStatus("emulator", "/sdk/emulator/emulator", True, True, True, "OK")
        avdmanager = BinaryStatus("avdmanager", "/sdk/cmdline-tools/latest/bin/avdmanager", True, True, True, "OK")
        sdkmanager = BinaryStatus("sdkmanager", "/sdk/cmdline-tools/latest/bin/sdkmanager", True, True, True, "OK")
        return EnvironmentStatus(
            sdk_root="/sdk",
            os_name="Linux",
            emulator=emulator,
            avdmanager=avdmanager,
            sdkmanager=sdkmanager,
            can_list_avds=True,
            can_launch=True,
            can_create=True,
            can_edit=True,
            can_delete=True,
            can_list_images=True,
            can_list_devices=True,
            is_ready=True,
            needs_setup=False,
            is_partial=False,
            summary="Entorno listo.",
        )

    def test_environment_status_round_trips_without_probes(self) -> None:
        original = self._status()
        restored = deserialize_environment_status(serialize_environment_status(original))

        self.assertEqual(restored, original)

    def test_invalid_environment_cache_payload_is_ignored(self) -> None:
        self.assertIsNone(deserialize_environment_status({"sdk_root": "/sdk"}))
        self.assertIsNone(deserialize_environment_status(None))

    def test_environment_cache_signature_changes_when_path_changes(self) -> None:
        base = environment_cache_signature("/sdk", "/emu", "/avd", "/sdkmgr", "Linux")
        changed = environment_cache_signature("/sdk2", "/emu", "/avd", "/sdkmgr", "Linux")

        self.assertNotEqual(base, changed)


if __name__ == "__main__":
    unittest.main()
