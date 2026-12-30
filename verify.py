"""Compare both intake routes against the same expected physical outcomes."""
import argparse
from pathlib import Path
import json

from keypath.__main__ import analyze
from keypath import matrix
from keypath.eda import export

BASE = Path(__file__).resolve().parent / "examples"
RULE = json.loads((BASE / "rule.json").read_text(encoding="utf-8"))
CASES = {"series": [False, False, False, True],
         "parallel": [False, True, True, True],
         "reverse": [False, False, False, False]}


def verify_matrix(cli, live):
    base = BASE / "matrix"
    source = (base / "Sugar16.net").read_text(encoding="utf-8")
    rule = json.loads((base / "layout.json").read_text(encoding="utf-8"))
    data = matrix.analyze(source, rule, ["all"])
    board = data["board"]
    if live:
        actual = export(base / "方糖16" / "方糖16.eprj3", cli)
        if matrix.layout(actual, rule) != board:
            raise SystemExit("方糖16 工程与网表引脚或方向不一致")
    broken, original = data["runs"]
    single = matrix.summarize(board, ["D1"])
    for title, run, count in [("全部短接", broken, 63436), ("仅短接 D1", single, 19759),
                              ("原网表", original, 0)]:
        if run["wrong"] != count or run["total"] != 65536:
            raise SystemExit(f"{title} 结果不符")
        print(f"方糖16 · {title} · {count} / 65536 种偏差 · 符合测试预期")
    html = (BASE.parent / "docs" / "matrix.html").read_text(encoding="utf-8")
    if html != matrix.report(data):
        raise SystemExit("网页报告已过期，请重新生成 docs/matrix.html")
    if live:
        print("方糖16 · 工程与网表的引脚、网络与二极管方向一致")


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
    verify_matrix(cli, live)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="同时重新读取四个 .eprj3 工程")
    parser.add_argument("--cli", help="嘉立创 EDA 专业版 CLI 路径")
    args = parser.parse_args()
    verify(args.cli, args.live)
