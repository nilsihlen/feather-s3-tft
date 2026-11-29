import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

import heartbeat  # noqa: E402


class HeartbeatTests(unittest.TestCase):
    def test_round_trip(self):
        memory = bytearray(64)
        heartbeat.write(memory, 3 * 86400 + 4 * 3600, 1795000000, 1800000, 120000, 2300000)
        beat = heartbeat.read(memory)
        self.assertEqual(beat["uptime_s"], 3 * 86400 + 4 * 3600)
        self.assertEqual(beat["epoch"], 1795000000)
        self.assertEqual(beat["idf_block"], 120000)

    def test_empty_or_cleared_memory_is_none(self):
        self.assertIsNone(heartbeat.read(bytearray(64)))
        memory = bytearray(64)
        heartbeat.write(memory, 1, 2, 3, 4, 5)
        heartbeat.clear(memory)
        self.assertIsNone(heartbeat.read(memory))

    def test_missing_values_become_zero(self):
        memory = bytearray(64)
        heartbeat.write(memory, 10.7, None, 3, 4, 5)
        self.assertEqual(heartbeat.read(memory)["epoch"], 0)
        self.assertEqual(heartbeat.read(memory)["uptime_s"], 10)

    def test_duration(self):
        self.assertEqual(heartbeat.duration(42 * 60), "42 min")
        self.assertEqual(heartbeat.duration(5 * 3600 + 12 * 60), "5 t 12 min")
        self.assertEqual(heartbeat.duration(3 * 86400 + 4 * 3600 + 59), "3 d 4 t")

    def test_log_line_and_last_crash(self):
        beat = {"uptime_s": 3 * 86400 + 4 * 3600, "epoch": 1, "gc_free": 2,
                "idf_block": 3, "idf_free": 4}
        line = heartbeat.log_line("HARD_FAULT", beat)
        self.assertTrue(line.startswith("HARD_FAULT oppetid=3 d 4 t epoke=1"))
        self.assertEqual(heartbeat.log_line("WATCHDOG", None), "WATCHDOG ingen livstegn")
        self.assertEqual(heartbeat.last_crash(""), (0, None))
        self.assertEqual(heartbeat.last_crash("a\nb\n\n"), (2, "b"))

    def test_log_is_capped(self):
        lines = []
        for index in range(heartbeat.KEEP_LINES + 5):
            lines = heartbeat.append(lines, str(index))
        self.assertEqual(len(lines), heartbeat.KEEP_LINES)
        self.assertEqual(lines[-1], str(heartbeat.KEEP_LINES + 4))


if __name__ == "__main__":
    unittest.main()
