"""Conservative parser for the Protel2 dialect exported by JLCEDA Pro."""
import ast
import re
from collections import defaultdict


def parse(text, *, diode_labels=False):
    lines = iter(line.strip() for line in text.lstrip("\ufeff").splitlines())
    if next(lines, "") != "PROTEL NETLIST 2.0":
        raise ValueError("需要 Protel2 格式网表")
    components, pins, net_of, polarity = set(), defaultdict(list), {}, {}
    seen = set()
    for tok in lines:
        if not tok:
            continue
        if tok not in ("[", "("):
            raise ValueError("无法识别网表区块 " + tok[:30])
        end = "]" if tok == "[" else ")"
        block = []
        for line in lines:
            if line == end:
                break
            block.append(line)
        else:
            raise ValueError("网表截断，缺少 " + end)
        if tok == "[":
            if len(block) < 2 or block[0] != "DESIGNATOR" or not block[1]:
                raise ValueError("缺失元件位号 DESIGNATOR")
            ref = block[1]
            if ref in components:
                raise ValueError(f"{ref} 位号重复")
            components.add(ref)
            continue
        if len(block) < 2 or not block[0] or block[0] in seen:
            raise ValueError("网络为空或重名，请检查网表")
        net = block[0]
        seen.add(net)
        for line in block[1:]:
            if not line:
                continue
            fields = line.split()
            pin = fields[0]
            ref, dash, num = pin.rpartition("-")
            if not dash or not ref or not num or pin in net_of:
                raise ValueError(f"{pin} 引脚重复或名称无效")
            net_of[pin] = net
            pins[ref].append(pin)
            if len(fields) > 1 and fields[1].endswith(("-+", "--")):
                polarity[pin] = fields[1][-1]
            elif diode_labels and len(fields) > 1 and fields[1].endswith(("-A", "-K")):
                polarity[pin] = fields[1][-1]
    if not components or not net_of:
        raise ValueError("没有完整的元件或网络数据")
    if set(pins) != components:
        raise ValueError("器件或引脚定义缺失：" + ", ".join(sorted(set(pins) ^ components)))
    return dict(pins), net_of, polarity


def expectation(expr, keys):
    """Interpret boolean operations only. Never execute supplied code."""
    if not isinstance(expr, str) or len(expr) > 256:
        raise ValueError("expect 需要 256 字符以内的条件")
    try:
        root = ast.parse(expr, mode="eval").body
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("expect 条件语法错误") from exc

    def compile_node(node):
        if isinstance(node, ast.Name) and node.id in keys:
            return lambda state: state[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            inner = compile_node(node.operand)
            return lambda state: not inner(state)
        if isinstance(node, ast.BoolOp):
            op = all if isinstance(node.op, ast.And) else any
            children = [compile_node(arg) for arg in node.values]
            return lambda state: op(check(state) for check in children)
        raise ValueError("expect 只允许已声明的按键名、括号及 and / or / not")
    return compile_node(root)


def validate(spec, pins, net, polarity):
    if not isinstance(spec, dict):
        raise ValueError("规则必须是 JSON 对象")
    fields = {"supply", "led", "switches", "resistors", "expect"}
    if set(spec) - fields:
        raise ValueError("未知规则字段：" + ", ".join(sorted(set(spec) - fields)))
    roles = []
    for field, tip in [("supply", "电源正负端"), ("led", "LED 阳极和阴极")]:
        pair = spec.get(field)
        if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(x, str) and x in net for x in pair):
            raise ValueError(f"请确认{tip}引脚 {field}，网表位号：" + ", ".join(pins))
        ref = pair[0].rsplit("-", 1)[0]
        if set(pair) != set(pins[ref]) or len(set(pair)) != 2:
            raise ValueError(f"{ref} 的{tip}必须为同一双脚器件的两个引脚")
        if net[pair[0]] == net[pair[1]]:
            raise ValueError(f"{ref} 的{tip}接在同一网络")
        for pin, sign in zip(pair, "+-"):
            if pin in polarity and polarity[pin] != sign:
                raise ValueError(f"{pin} 的{tip}配置与网表极性冲突")
        roles.append(ref)
    sw, resistors = spec.get("switches"), spec.get("resistors")
    if not isinstance(sw, dict) or not 1 <= len(sw) <= 8:
        raise ValueError("请配置 1 至 8 个按键")
    for ref, kind in sw.items():
        if kind not in ("NO", "NC") or not re.fullmatch(r"[A-Za-z_]\w*", ref):
            raise ValueError(f"{ref} 需要有效的按键名和常开 NO 或常闭 NC 定义")
    if not isinstance(resistors, list) or not all(isinstance(x, str) for x in resistors):
        raise ValueError("resistors 必须为电阻位号列表")
    roles += list(sw) + resistors
    if len(set(roles)) != len(roles):
        raise ValueError("同一位号重复配置，或承担多种角色")
    unknown = sorted(set(pins) - set(roles))
    if unknown:
        raise ValueError("未定义或暂不支持的元件：" + ", ".join(unknown))
    for ref in roles:
        if len(pins.get(ref, [])) != 2:
            raise ValueError(f"{ref} 缺失或连接的引脚数量不是两个")
    if len(roles) > 64:
        raise ValueError("超出简单回路范围（最多 64 个器件）")
    return expectation(spec.get("expect"), sw)
