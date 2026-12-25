from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from keypath.check import check, exit_code
from keypath.__main__ import report

EX = Path(__file__).resolve().parents[1] / "examples"
RULE = json.loads((EX / "rule.json").read_text(encoding="utf8"))


def source(case):
    return (EX / f"{case}.net").read_text(encoding="utf8")


class Check(unittest.TestCase):
    def setUp(self):
        self.rule = deepcopy(RULE)

    def run_case(self, case, expected_status):
        result = check(source(case), self.rule)
        self.assertEqual(exit_code(result), expected_status, result["issue"])
        return result["rows"]

    def test_series(self):
        rows = self.run_case("series", 0)
        self.assertEqual([r["actual"] for r in rows], [False, False, False, True])
        self.assertEqual(rows[-1]["nets"], ["VCC_3V3", "KEYS", "BOTH", "LED_A", "GND"])

    def test_parallel_and_repair(self):
        rows = self.run_case("parallel", 1)
        self.assertEqual([r["status"] for r in rows], ["pass","fail","fail","pass"])
        for row, skipped in zip(rows[1:3], ["SW2", "SW1"]):
            self.assertIn(skipped, row["reason"])
            self.assertFalse(any(p.startswith(skipped+"-") for p in row["path"]))
            self.assertEqual(row["path"][1], row["pressed"][0] + "-1")
        self.run_case("series", 0)

    def test_reverse(self):
        rows = self.run_case("reverse", 1)
        self.assertEqual([r["actual"] for r in rows], [False] * 4)
        self.assertEqual(rows[-1]["kind"], "reverse")
        self.assertEqual(rows[-1]["path"][-3:], ["D1-2", "D1-1", "J1-2"])

    def test_nc(self):
        self.rule["switches"]["SW2"] = "NC"
        self.rule["expect"] = "SW1 and not SW2"
        self.assertEqual([r["actual"] for r in self.run_case("series", 0)], [False, True, False, False])

    def test_changed_spec(self):
        self.rule["expect"] = "SW1 or SW2"
        self.run_case("parallel", 0)
        self.run_case("series", 1)

    def test_missing_role(self):
        self.rule["resistors"] = []
        self.assertIn("R1", check(source("series"), self.rule)["issue"])

    def test_ambiguous_led(self):
        for led in (None, ["D1-1"], ["D1-2", "D1-1"], ["D1-1", "D1-1"]):
            self.rule["led"] = led
            self.run_case("series", 2)

    def test_malformed_netlist(self):
        t = source("series")
        for data in ("",t[:-3],t.replace("SW2-1 ", "SW1-1 "), t.replace("D1-2 ", "ZZ-2 ")):
            self.assertEqual(exit_code(check(data, RULE)), 2)

    def test_no_code_in_rule(self):
        for expr in ["unknown or SW1", "SW1 + SW2", "SW1()", "True", "SW1 and ("]:
            self.rule["expect"] = expr
            self.run_case("series", 2)

    def test_bypass(self):
        # Create a parallel resistor from source to ground.
        t = source("series").replace("[\nDESIGNATOR", "[\nDESIGNATOR\nR2\n]\n[\nDESIGNATOR",1)
        t = t.replace("J1-1 ", "R2-1 Passive\nJ1-1 ").replace("J1-2 ", "R2-2 Passive\nJ1-2 ")
        self.rule["resistors"].append("R2")
        result = check(t, self.rule)
        self.assertEqual(exit_code(result), 2)
        self.assertEqual(result["rows"][0]["kind"], "bypass")

    def test_html_escape(self):
        s = report([{"issue": "</script><script>alert('x')</script>"}])
        self.assertEqual(s.count("</script>"), 1)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.json"
            for case,code in [("series",0),("parallel",1),("reverse",1),("absent",2)]:
                cmd = [sys.executable, "-m", "keypath", str(EX / (case+".net")),
                       "-r", str(EX / "rule.json"), "--json", str(out)]
                run = subprocess.run(cmd, cwd=EX.parent, capture_output=True)
                self.assertEqual(run.returncode, code)
                self.assertEqual(json.loads(out.read_text(encoding="utf8"))[0]["code"], code)
