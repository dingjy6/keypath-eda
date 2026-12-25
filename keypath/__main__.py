"""Command line entry point for a single board or a regression set."""
import argparse
import json
from pathlib import Path
import sys

from .check import check, exit_code
from .eda import export


def reject_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"规则键重复：{key}")
        result[key] = value
    return result


def read(path):
    return path.read_text(encoding="utf-8-sig")


def analyze(path, rule, cli):
    try:
        suffix = path.suffix.lower()
        if suffix not in {".net", ".eprj3"}:
            raise ValueError("仅接受 .net 或 .eprj3")
        source = read(path) if suffix == ".net" else export(path, cli)
        result = check(source, rule)
    except (OSError, ValueError, KeyError) as exc:
        result = {"rows": [], "issue": str(exc)}
    return dict(result, name=path.name, code=exit_code(result))


def describe(result):
    print(f"\n{result['name']}   " + ["符合预期", "发现偏差", "待确认"][result["code"]])
    if result["issue"]:
        print("  " + result["issue"])
    light = {True: "亮", False: "灭", None: "未知"}
    for row in result["rows"]:
        keys = " + ".join(row["pressed"]) or "都松开"
        mark = {"pass": "OK", "fail": "!!", "review": "??"}[row["status"]]
        print(f"  {mark}  {keys}    预期{light[row['expected']]} / 实际{light[row['actual']]}    {row['reason']}")
        if row["path"]:
            print("      " + " → ".join(row["path"]))


def report(records):
    # Data inside an HTML script block must never contain a literal closing tag.
    encoded = json.dumps(records, ensure_ascii=True).replace("<", r"\u003c")
    return read(Path(__file__).with_name("report.html")).replace("/*results*/", encoded)


def main(argv=None):
    parser = argparse.ArgumentParser(description="按键接对了吗？检查嘉立创 EDA 开关与 LED 通路。")
    parser.add_argument("inputs", metavar="INPUT", type=Path, nargs="+")
    parser.add_argument("-r", "--rule", required=True, type=Path, help="JSON 接线约定")
    parser.add_argument("--cli", help="嘉立创 EDA 专业版命令行路径")
    parser.add_argument("-o", "--html", type=Path, help="写出独立网页报告")
    parser.add_argument("--json", type=Path, help="写出机器可读的检查结果")
    opts = parser.parse_args(argv)
    try:
        inputs = {p.resolve() for p in [*opts.inputs, opts.rule]}
        for out, suffix in [(opts.html, ".html"), (opts.json, ".json")]:
            if out and (out.resolve() in inputs or out.suffix.lower() != suffix or out.is_symlink()):
                raise ValueError(f"输出需为独立的 {suffix} 文件")
        rule = json.loads(read(opts.rule), object_pairs_hook=reject_duplicates)
        results = [analyze(p, rule, opts.cli) for p in opts.inputs]
        for item in results:
            describe(item)
        for out, data in [(opts.json, lambda: json.dumps(results, ensure_ascii=False, indent=2)),
                          (opts.html, lambda: report(results))]:
            if out:
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(data(), encoding="utf-8")
                print(f"\n报告 → {out}")
        return max(r["code"] for r in results)
    except (OSError, ValueError) as exc:
        print(f"待确认：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
