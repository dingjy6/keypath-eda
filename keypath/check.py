"""Electrical connectivity witnesses, not a current or brightness model."""
from collections import defaultdict, deque
from itertools import product

from .netlist import parse, validate


def route(graph, net, start, end):
    """Shortest closed path between two pins, excluding the LED."""
    queue = deque([(net[start], [start])])
    visited = {net[start]}
    while queue:
        node, path = queue.popleft()
        if node == net[end]:
            return path + [end]
        for a, b in graph[node]:
            if net[b] not in visited:
                visited.add(net[b])
                queue.append((net[b], path + [a, b]))
    return None


def trace(spec, pins, net, state, wanted):
    source, ground = spec["supply"]
    anode, cathode = spec["led"]
    graph = defaultdict(list)
    opened = []
    for ref in spec["resistors"] + list(state):
        if ref in state and state[ref] != (spec["switches"][ref] == "NO"):
            opened.append(ref)
            continue
        a, b = pins[ref]
        graph[net[a]].append((a, b))
        graph[net[b]].append((b, a))

    def row(actual, reason, path=None, kind=""):
        path = path or []
        return {"pressed": [r for r in state if state[r]], "expected": wanted,
                "actual": actual, "reason": reason, "kind": kind,
                "status": "review" if actual is None else "pass" if actual == wanted else "fail",
                "path": path, "nets": [net[p] for p in path[::2]]}

    bypass = route(graph, net, source, ground)
    if bypass:
        return row(None, "存在绕过 LED 的电源回路，请核对分流或短接", bypass, "bypass")
    # No bypass: the two power rails belong to disjoint components.
    # Joining their shortest witnesses through the LED cannot repeat a net.
    for first, last in ((anode, cathode), (cathode, anode)):
        incoming = route(graph, net, source, first)
        outgoing = route(graph, net, last, ground)
        if not incoming or not outgoing:
            continue
        path = incoming + outgoing
        if first == cathode:
            return row(False, f"LED 方向相反，路径从阴极 {first} 进入，阳极 {last} 离开", path, "reverse")
        used = {pin.rsplit("-", 1)[0] for pin in path}
        skipped = [ref for ref in state if ref not in used]
        reason = "存在正向通路"
        if skipped:
            reason += "，绕过 " + "、".join(skipped)
        if not used.intersection(spec["resistors"]):
            reason += "，路径中未找到限流电阻"
        return row(True, reason, path, "forward")
    text = "、".join(opened) + " 断开，未形成通路" if opened else "触点均闭合，仍无完整通路，请检查供电与接线"
    return row(False, text, kind="open")


def inspect(text, spec):
    pins, net, polarity = parse(text)
    predicate = validate(spec, pins, net, polarity)
    rows = []
    keys = list(spec["switches"])
    for values in product((False, True), repeat=len(keys)):
        state = dict(zip(reversed(keys), values))
        state = {ref: state[ref] for ref in keys}
        rows.append(trace(spec, pins, net, state, predicate(state)))
    return {"rule": spec, "net": net, "rows": rows, "issue": ""}


def check(text, spec):
    try:
        return inspect(text, spec)
    except ValueError as exc:
        return {"rows": [], "issue": str(exc)}


def exit_code(result):
    states = {item["status"] for item in result["rows"]}
    if result["issue"] or not states or "review" in states:
        return 2
    return int("fail" in states)
