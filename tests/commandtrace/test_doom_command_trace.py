import json
import tempfile
import unittest
from pathlib import Path

from tools.doom_command_trace import (
    TraceDocument,
    TraceError,
    _metadata_differences,
    compare_traces,
    read_trace,
    trace_to_v109,
)


def header(**overrides):
    result = {
        "type": "header",
        "schema": "doom-command-trace",
        "version": 1,
        "engine": "VKDOOM",
        "engineVersion": "test",
        "map": "MAP01",
        "skill": 2,
        "deathmatch": 0,
        "respawn": False,
        "fast": False,
        "noMonsters": False,
        "playerCount": 1,
        "consolePlayer": 0,
        "ticrate": 35,
        "ticdup": 1,
        "rngSeed": 123,
        "startGameTic": 0,
        "demoplayback": False,
    }
    result.update(overrides)
    return result


def tic(index=0, **cmd_overrides):
    command = {
        "forwardmove": 50 * 256,
        "sidemove": 0,
        "upmove": 0,
        "yaw": 0,
        "pitch": 0,
        "roll": 0,
        "buttons": 1,
        "consistency": 0,
        "classicWeapon": None,
        "weaponClass": "",
    }
    command.update(cmd_overrides)
    return {
        "type": "tic",
        "tic": index,
        "gameTic": index,
        "map": "MAP01",
        "cmd": command,
        "specials": "",
        "state": {
            "position16_16": [index, 0, 0],
            "momentum16_16": [0, 0, 0],
            "angleBam": 0,
            "health": 100,
            "playerState": 0,
            "kills": 0,
            "items": 0,
            "secrets": 0,
            "readyWeapon": "Pistol",
        },
    }


class CommandTraceTests(unittest.TestCase):
    def test_reads_complete_trace(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.jsonl"
            path.write_text("\n".join(map(json.dumps, [header(), tic(), {"type": "end", "tics": 1}])) + "\n", encoding="utf-8")
            trace = read_trace(path)
            self.assertEqual(len(trace.tics), 1)
            self.assertTrue(trace.ended)

    def test_keeps_complete_prefix_when_process_ends_mid_record(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "interrupted.jsonl"
            path.write_text("\n".join(map(json.dumps, [header(), tic()])) + "\n{\"type\":\"tic\",\"tic\":1", encoding="utf-8")
            trace = read_trace(path)
            self.assertEqual(len(trace.tics), 1)
            self.assertFalse(trace.ended)
            self.assertTrue(trace.truncated)

    def test_emits_valid_v109_doom2_header_and_short_tics(self):
        source = TraceDocument(Path("source.jsonl"), header(skill=3, fast=True), [tic()], True)
        demo, stats = trace_to_v109(source)
        self.assertEqual(demo[:13], bytes((109, 3, 1, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0)))
        self.assertEqual(demo[13:], bytes((50, 0, 0, 1, 0x80)))
        self.assertEqual(stats.tics, 1)

    def test_encodes_doom_ii_super_shotgun_extra_weapon_bit(self):
        source = TraceDocument(Path("source.jsonl"), header(), [tic(classicWeapon=8, weaponClass="SuperShotgun")], True)
        demo, _ = trace_to_v109(source)
        self.assertEqual(demo[-2], 0x55)

    def test_reports_yaw_quantization(self):
        source = TraceDocument(Path("source.jsonl"), header(), [tic(yaw=0x1234)], True)
        demo, stats = trace_to_v109(source)
        self.assertEqual(demo[15], 0x12)
        self.assertEqual(stats.quantized_yaw_tics, 1)

    def test_drops_only_the_known_pitch_limit_setup_command(self):
        row = tic()
        row["specials"] = "3f5a5a"
        demo, stats = trace_to_v109(TraceDocument(Path("source.jsonl"), header(), [row], True))
        self.assertEqual(demo[-1], 0x80)
        self.assertEqual(stats.ignored_pitch_limit_commands, 1)

    def test_rejects_unrepresentable_controls_and_specials(self):
        for row, reason in (
            (tic(upmove=1), "vertical movement"),
            (tic(buttons=1 | 4), "jump/crouch"),
            (tic(classicWeapon=None, weaponClass="INVUSEALL"), "has no vanilla weapon mapping"),
        ):
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(TraceError, reason):
                    trace_to_v109(TraceDocument(Path("source.jsonl"), header(), [row], True))

        row = tic()
        row["specials"] = "2400000000"
        with self.assertRaisesRegex(TraceError, "special commands"):
            trace_to_v109(TraceDocument(Path("source.jsonl"), header(), [row], True))

    def test_rejects_non_vanilla_game_setup(self):
        with self.assertRaisesRegex(TraceError, "single-player"):
            trace_to_v109(TraceDocument(Path("source.jsonl"), header(playerCount=2), [tic()], True))
        with self.assertRaisesRegex(TraceError, "map name"):
            trace_to_v109(TraceDocument(Path("source.jsonl"), header(map="MAP99"), [tic()], True))

    def test_comparison_reports_first_command_and_state_divergence(self):
        left = TraceDocument(Path("left.jsonl"), header(), [tic(0), tic(1)], True)
        changed = tic(1)
        changed["cmd"]["forwardmove"] = 0
        changed["state"]["health"] = 94
        right = TraceDocument(Path("right.jsonl"), header(engine="VANILLA"), [tic(0), changed], True)
        command_tic, command_diffs, state_tic, state_diffs = compare_traces(
            left, right, ("position16_16", "health"))
        self.assertEqual(command_tic, 1)
        self.assertIn("vanillaCmd.forwardmove", command_diffs[0])
        self.assertEqual(state_tic, 1)
        self.assertIn("state.health", state_diffs[0])

    def test_comparison_uses_vanilla_projection_over_engine_only_buttons(self):
        left_row = tic(buttons=1 | (1 << 25))
        right_row = tic(buttons=1)
        canonical = {
            "forward": 50,
            "side": 0,
            "angleturn": 0,
            "buttons": 1,
            "classicWeapon": None,
            "yawQuantized": False,
            "representable": True,
        }
        left_row["vanillaCmd"] = dict(canonical)
        right_row["vanillaCmd"] = dict(canonical)
        left = TraceDocument(Path("left.jsonl"), header(), [left_row], True)
        right = TraceDocument(Path("right.jsonl"), header(engine="VANILLA"), [right_row], True)
        command_tic, _, state_tic, _ = compare_traces(left, right, ("health",))
        self.assertIsNone(command_tic)
        self.assertIsNone(state_tic)

    def test_comparison_ignores_yaw_quantization_diagnostics(self):
        left_row = tic(yaw=-96)
        right_row = tic(yaw=-256)
        serialized = {
            "forward": 0,
            "side": 0,
            "angleturn": -1,
            "buttons": 0,
            "classicWeapon": None,
        }
        left_row["vanillaCmd"] = {**serialized, "yawQuantized": True, "representable": True}
        right_row["vanillaCmd"] = {**serialized, "yawQuantized": False, "representable": True}
        left = TraceDocument(Path("left.jsonl"), header(), [left_row], True)
        right = TraceDocument(Path("right.jsonl"), header(engine="VKDOOM replay"), [right_row], True)

        command_tic, _, state_tic, _ = compare_traces(left, right, ("health",))

        self.assertIsNone(command_tic)
        self.assertIsNone(state_tic)

    def test_run_metadata_comparison_includes_rng_seed_and_start_tic(self):
        differences = _metadata_differences(
            header(rngSeed=100, startGameTic=0),
            header(rngSeed=200, startGameTic=4),
        )
        self.assertEqual(
            differences,
            ["rngSeed: 100 != 200", "startGameTic: 0 != 4"],
        )


if __name__ == "__main__":
    unittest.main()
