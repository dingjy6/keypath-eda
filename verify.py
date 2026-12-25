"""Compare both intake routes against the same expected physical outcomes."""
import argparse
from pathlib import Path
import json

from keypath.__main__ import analyze

BASE = Path(__file__).resolve().parent / "examples"
RULE = json.loads((BASE / "rule.json").read_text(encoding="utf-8"))
CASES = {"series": [False, False, False, True],
         "parallel": [False, True, True, True],
         "reverse": [False, False, False, False]}


def verify(cli=None, live=False):
    for case, expected in CASES.items():
        net = analyze(BASE / (case + ".net"), RULE, None)
        if [r["actual"] for r in net["rows"]] != expected or net["code"] != int(case != "series"):
            raise SystemExit(f"{case} 网表结果不符 {net['issue']}")
        if live:
            project = analyze(BASE / case / (case + ".eprj3"), RULE, cli)
            if project["issue"] or any(project[k] != net[k] for k in ("code", "net", "rows")):
                raise SystemExit(f"{case} 工程与网表不一致 {project['issue']}")
        count = sum(r["status"] == "fail" for r in net["rows"])
        print(f"{case:10}  4 种按法 · {count} 项偏差 · 符合测试预期" + (" · 工程与网表一致" if live else ""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="同时重新读取三个 .eprj3 工程")
    parser.add_argument("--cli", help="嘉立创 EDA 专业版 CLI 路径")
    args = parser.parse_args()
    verify(args.cli, args.live)
