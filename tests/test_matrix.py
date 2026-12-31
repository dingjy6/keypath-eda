from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from keypath.matrix import analyze, diagnose, graph, layout, report, scanner, witness

EX = Path(__file__).resolve().parents[1] / "examples" / "matrix"
NET = (EX / "Sugar16.net").read_text(encoding="utf-8")
RULE = json.loads((EX / "layout.json").read_text(encoding="utf-8"))


class Matrix(unittest.TestCase):
    def setUp(self):
        self.board = layout(NET, RULE)

    def test_one_short_against_closed_form(self):
        # With only D1 shorted the only reverse crossing is row 1 -> col 1.
        scan = scanner(self.board, graph(self.board, ["D1"]))
        for mask in range(65536):
            extra = 0
            if mask & 1:
                for offset in (4, 8, 12):
                    if mask & (1 << offset):
                        extra |= (mask & 14) << offset
            self.assertEqual(scan(mask), mask | extra)

    def test_demo_and_repair(self):
        data = analyze(NET, RULE, ["all"])
        broken, normal = data["runs"]
        self.assertEqual((broken["wrong"], normal["wrong"]), (63436, 0))
        self.assertEqual(broken["counts"][3], dict(total=560, wrong=144, ghost=144, missing=0))
        first = broken["examples"][0]
        self.assertEqual(first["pressed"], ["SW1", "SW2", "SW5"])
        self.assertEqual(first["observed"], ["SW1", "SW2", "SW5", "SW6"])
        self.assertEqual(first["diagnosis"], dict(matches_original=False, candidates=["D1"]))
        fault, = first["faults"]
        self.assertEqual(fault["key"], "SW6")
        self.assertEqual(fault["path"][::3], ["COL2", "K2", "ROW1", "K1", "COL1", "K5", "ROW2"])
        self.assertEqual(fault["path"][7:9], ["D1-1", "D1-2"])

    def test_full_reading_not_just_first_ghost(self):
        mask = (1 << 5) | (1 << 6) | (1 << 9)
        self.assertEqual(diagnose(self.board, mask, mask | (1 << 10))["candidates"], ["D6"])
        self.assertEqual(diagnose(self.board, 19, 19), dict(matches_original=True, candidates=[]))
        # Extra keys SW6 and SW16 in two disjoint rectangles need two faults.
        both = 19 | (19 << 10)
        observed = scanner(self.board, graph(self.board, ["D1", "D11"]))(both)
        self.assertEqual(observed, 51 | (51 << 10))
        self.assertEqual(diagnose(self.board, both, observed), dict(matches_original=False, candidates=[]))
        self.assertEqual(diagnose(self.board, 19, 18)["candidates"], [])
        for invalid in [-1, 65536, "19", None]:
            with self.assertRaises(ValueError):
                diagnose(self.board, 19, invalid)

    def test_ambiguous_parallel_reverse_paths_keep_both_candidates(self):
        board = deepcopy(self.board)
        _, a, b = next(edge for edge in board["edges"] if edge[0] == "D1")
        board["diodes"].append("DX")
        board["net"].update({"DX-1": board["net"][a], "DX-2": board["net"][b]})
        board["edges"].append(["DX", "DX-1", "DX-2"])
        self.assertEqual(diagnose(board, 19, 51)["candidates"], ["D1", "DX"])

    def test_reversed_part_comes_from_netlist(self):
        source = NET.replace("D1-2 1N4148W_C2099-A", "D1-2 1N4148W_C2099-K").replace(
            "D1-1 1N4148W_C2099-K", "D1-1 1N4148W_C2099-A")
        board = layout(source, RULE)
        adj = graph(board, [])
        scan = scanner(board, adj)
        self.assertEqual(scan(1), 0)
        self.assertTrue(diagnose(board, 1, 0)["matches_original"])
        fault, = witness(board, adj, 1, 0)["faults"]
        self.assertEqual(fault["kind"], "missing")
        self.assertEqual(fault["reverse_probe"][:3], ["ROW1", "D1-1", "D1-2"])
        self.assertEqual(scan(19), 50)  # missed SW1 and phantom SW6 at once

    def test_connector_swap(self):
        rule = deepcopy(RULE)
        rule["columns"][:2] = rule["columns"][1::-1]
        board = layout(NET, rule)
        self.assertEqual(scanner(board, graph(board, []))(1), 2)

    def test_invalid_layouts(self):
        for changes in ({"unused": []}, {"keys": []}, {"columns": ["J2-2"] * 4},
                        {"diodes": ["D1"]}, {"unknown": 1}, {"rows": [None]},
                        {"keys": [["SW1"] * 4] * 4}, {"diodes": ["SW1"]}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                layout(NET, {**RULE, **changes})
        with self.assertRaisesRegex(ValueError, "D1 缺少"):
            layout(NET.replace("D1-2 1N4148W_C2099-A", "D1-2 unknown"), RULE)
        with self.assertRaisesRegex(ValueError, "短接目标"):
            analyze(NET, RULE, ["D17"])

    def test_no_diodes_and_arbitrary_names(self):
        source = """PROTEL NETLIST 2.0
[
DESIGNATOR
KB
]
[
DESIGNATOR
P
]
(
UP
P-2
KB-1
)
(
DOWN
P-1
KB-2
)
"""
        spec = dict(mode="matrix", keys=[["KB"]], rows=["P-1"], columns=["P-2"], diodes=[])
        self.assertEqual(analyze(source, spec)["runs"][0]["wrong"], 0)

    def test_cli_protects_rule_and_escapes_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "layout.json"
            path.write_text("{}", encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "keypath.matrix", str(EX / "Sugar16.net"),
                                     "-r", str(path), "--json", str(path)], capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(path.read_text(), "{}")
        self.assertNotIn("</script><x>", report({"text": "</script><x>"}))
