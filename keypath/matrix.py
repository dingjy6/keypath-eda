"""Active-low matrix analysis. Bit i refers to position i in row-major order."""
from collections import deque
from pathlib import Path
import argparse
import json
import sys

from .__main__ import read, reject_duplicates
from .eda import export
from .netlist import parse


def names(values, label, allow_empty=False):
    if (not isinstance(values, list) or (not values and not allow_empty)
            or not all(isinstance(x, str) and x.strip() for x in values)
            or len(set(values)) != len(values)):
        raise ValueError(f"{label} 需要互不重复的名称列表")
    return values


def layout(source, spec):
    pins, net, signs = parse(source, diode_labels=True)
    if (not isinstance(spec, dict) or spec.get("mode") != "matrix"
            or set(spec) - {"mode", "rows", "columns", "keys", "diodes", "unused"}):
        raise ValueError("请检查矩阵规则的 mode 和字段名")
    rows = names(spec.get("rows"), "rows")
    cols = names(spec.get("columns"), "columns")
    grid = spec.get("keys")
    if (not isinstance(grid, list) or len(grid) != len(rows)
            or any(not isinstance(r, list) or len(r) != len(cols) for r in grid)
            or len(rows) * len(cols) > 16):
        raise ValueError("keys 必须与行列数一致，最多 16 键")
    keys = names([key for row in grid for key in row], "keys")
    diodes = names(spec.get("diodes"), "diodes", True)
    spare = names(spec.get("unused", []), "unused", True)
    ports = names(rows + cols + spare, "行列及保留引脚")
    for pin in ports:
        if pin not in net:
            raise ValueError(f"网表没有端子 {pin}")
    connectors = {p.rsplit("-", 1)[0] for p in ports}
    names(keys + diodes + sorted(connectors), "元件角色")
    unknown = set(pins) - connectors - set(keys) - set(diodes)
    if unknown:
        raise ValueError("未声明元件：" + ", ".join(sorted(unknown)))
    if set(ports) != {p for ref in connectors for p in pins[ref]}:
        raise ValueError("接插件有未声明引脚，请核对 unused")
    if set(map(net.get, spare)) & {n for p, n in net.items() if p not in spare}:
        raise ValueError("保留端子接入了待测电路")
    if len(set(map(net.get, rows + cols))) != len(rows + cols):
        raise ValueError("扫描端子直接短接，请检查行列网络")
    if len(diodes) > 32:
        raise ValueError("最多支持 32 颗二极管")
    edges = []
    for ref in keys + diodes:
        if len(pins.get(ref, [])) != 2:
            raise ValueError(f"{ref} 必须有两个引脚")
        a, b = sorted(pins[ref])
        if ref in diodes:
            labels = [signs.get(p) for p in (a, b)]
            if labels in (["K", "A"], ["-", "+"]):
                a, b = b, a
            elif labels not in (["A", "K"], ["+", "-"]):
                raise ValueError(f"{ref} 缺少明确的 A/K 或 +/- 极性")
        edges.append([ref, a, b])
    return dict(rows=rows, columns=cols, keys=keys, diodes=diodes, edges=edges, net=net)


def graph(board, bridges):
    """Directed arcs carry a switch bit (0 for permanent) and pin evidence."""
    adj = {n: [] for n in board["net"].values()}
    net = board["net"]
    bits = {k: 1 << i for i, k in enumerate(board["keys"])}
    for ref, a, b in board["edges"]:
        bit = bits.get(ref, 0)
        adj[net[a]].append((net[b], bit, a, b))
        if bit or ref in bridges:
            adj[net[b]].append((net[a], bit, b, a))
    return adj


def trace(adj, start, end, mask):
    """Shortest conductive path, alternating network names and pin pairs."""
    q = deque([(start, [start])])
    seen = {start}
    while q:
        node, path = q.popleft()
        if node == end:
            return path
        for dest, bit, a, b in adj[node]:
            if dest not in seen and (not bit or mask & bit):
                seen.add(dest)
                q.append((dest, path + [a, b, dest]))
    return []


def scanner(board, adj):
    # Each column is a possible current source. Each reachable row would
    # pull it low in its own time slot; all other rows are high impedance.
    index = {n: i for i, n in enumerate(adj)}
    arcs = [[(index[n], bit) for n, bit, _, _ in edges] for edges in adj.values()]
    cols = [index[board["net"][p]] for p in board["columns"]]
    row_bits = [0] * len(adj)
    for r, pin in enumerate(board["rows"]):
        row_bits[index[board["net"][pin]]] = 1 << (r * len(cols))

    def scan(mask):
        actual = 0
        for c, start in enumerate(cols):
            seen = 1 << start
            queue = [start]
            for u in queue:
                actual |= row_bits[u] << c
                for v, bit in arcs[u]:
                    if (not bit or mask & bit) and not seen & (1 << v):
                        seen |= 1 << v
                        queue.append(v)
        return actual
    return scan


def diagnose(board, mask, observed):
    """Compare a complete reading with the original board and single shorts.

    Never infer the faulty part from the first path alone. More than one
    diode can produce the same reading, or it can match the baseline.
    """
    if not all(type(m) is int and 0 <= m < 1 << len(board["keys"]) for m in (mask, observed)):
        raise ValueError("按键掩码超出键盘范围")
    baseline = scanner(board, graph(board, ()))(mask)
    if baseline == observed:
        return dict(matches_original=True, candidates=[])
    candidates = [d for d in board["diodes"]
                  if scanner(board, graph(board, (d,)))(mask) == observed]
    return dict(matches_original=False, candidates=candidates)


def witness(board, adj, mask, actual):
    net, keys = board["net"], board["keys"]

    def labels(bits):
        return [k for i, k in enumerate(keys) if bits & (1 << i)]

    faults = []
    for i, key in enumerate(keys):
        if not (mask ^ actual) & (1 << i):
            continue
        r, c = divmod(i, len(board["columns"]))
        src, dst = board["columns"][c], board["rows"][r]
        ghost = bool(actual & (1 << i))
        path = trace(adj, net[src], net[dst], mask)
        backwards = [] if ghost else trace(adj, net[dst], net[src], mask)
        faults.append(dict(key=key, kind="ghost" if ghost else "missing",
                           column=src, row=dst, path=path, reverse_probe=backwards))
    return dict(pressed=labels(mask), observed=labels(actual), faults=faults,
                diagnosis=diagnose(board, mask, actual))


def summarize(board, bridges=()):
    if set(bridges) - set(board["diodes"]):
        raise ValueError("短接目标须为已声明的二极管")
    adj = graph(board, bridges)
    scan = scanner(board, adj)
    size = len(board["keys"])
    buckets = [dict(total=0, wrong=0, ghost=0, missing=0) for _ in range(size + 1)]
    examples = {}
    for mask in range(1 << size):
        actual = scan(mask)
        count = bin(mask).count("1")
        bucket = buckets[count]
        bucket["total"] += 1
        if actual == mask:
            continue
        bucket["wrong"] += 1
        bucket["ghost"] += int(bool(actual & ~mask))
        bucket["missing"] += int(bool(mask & ~actual))
        if count not in examples:
            examples[count] = witness(board, adj, mask, actual)
    return dict(bridges=list(bridges), total=1 << size, wrong=sum(b["wrong"] for b in buckets),
                counts=buckets, examples=[examples[n] for n in sorted(examples)])


def analyze(source, spec, bridge=None):
    board = layout(source, spec)
    runs = []
    if bridge:
        refs = board["diodes"] if bridge == ["all"] else bridge
        runs.append(summarize(board, names(refs, "短接位号")))
    runs.append(summarize(board))
    return dict(board=board, runs=runs)


def report(data):
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    return read(Path(__file__).with_name("matrix.html")).replace("/*data*/", payload)


def main(argv=None):
    p = argparse.ArgumentParser(description="矩阵键盘串键与漏键检查，列上拉、逐行拉低")
    p.add_argument("input", type=Path)
    p.add_argument("-r", "--rule", type=Path, required=True)
    p.add_argument("--cli", help="嘉立创 EDA 专业版命令行路径")
    p.add_argument("--bridge", action="append", help="模拟短接指定位号，可重复；all 表示全短接")
    p.add_argument("--json", type=Path)
    p.add_argument("-o", "--html", type=Path)
    args = p.parse_args(argv)
    try:
        for out, suffix in ((args.json, ".json"), (args.html, ".html")):
            if out and (out.suffix.lower() != suffix or out.is_symlink()
                        or out.resolve() in (args.input.resolve(), args.rule.resolve())):
                raise ValueError(f"输出需为独立的 {suffix} 文件")
        spec = json.loads(read(args.rule), object_pairs_hook=reject_duplicates)
        if args.input.suffix.lower() == ".net":
            source = read(args.input)
        elif args.input.suffix.lower() == ".eprj3":
            source = export(args.input, args.cli)
        else:
            raise ValueError("仅接受 .net 或 .eprj3")
        data = analyze(source, spec, args.bridge)
        for run in data["runs"]:
            title = "模拟短接 " + ", ".join(run["bridges"]) if run["bridges"] else "原网表"
            print(f"{title}：{run['total']} 种按法，{run['wrong']} 种偏差")
            if run["examples"]:
                ex = run["examples"][0]
                print("最少按键示例", ex["pressed"], "→", ex["observed"])
                diagnosis = ex["diagnosis"]
                if diagnosis["matches_original"]:
                    print("  原网表已能复现，请先检查接线与键位规则")
                elif diagnosis["candidates"]:
                    print("  可单独复现整组读数的短接候选（仅供排查）",
                          "、".join(diagnosis["candidates"]))
                else:
                    print("  单颗二极管短接无法复现整组读数")
                for fault in ex["faults"]:
                    print(f"  {fault['key']} {fault['column']} → {fault['row']}",
                          "误读" if fault["path"] else "漏读", " → ".join(fault["path"]))
                    if fault["reverse_probe"]:
                        print("  反向探测（仅供定位）", " → ".join(fault["reverse_probe"]))
        for out, render in ((args.html, report), (args.json, lambda d: json.dumps(d, ensure_ascii=False, indent=2))):
            if out:
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(render(data), encoding="utf-8")
        return int(any(run["wrong"] for run in data["runs"]))
    except (ValueError, OSError, KeyError) as exc:
        print(f"待确认：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
