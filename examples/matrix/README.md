# 方糖16 · 三个按键怎么读成了四个

[在线试按](https://dingjy6.github.io/keypath-eda/matrix.html) · [单文件报告](../../docs/matrix.html) · [工程目录](方糖16/) · [Protel2 网表](Sugar16.net) · [键位约定](layout.json)

同时按 1、2、5。短接二极管时，控制器在第二行会把第 6 键也读出来。切换到「原网表」保留这三个按键，误读就消失了。可以换一组键试试，例如 6、7、10 会多读 11。

## 沿着网表找原因

方糖16用四根列线、四根行线连 16 颗常开开关。控制器在板外，列上拉，每次只拉低一行，其他行高阻。扫描第二行时，列 2 如果存在通往行 2 的路径，就会读到第 6 键。短接二极管后，这条意外通路经过三个已按下的键。

~~~text
J2-3 · COL2 → SW2 → K2 → D2 → ROW1
                             ↓
                     D1-1 (K) → D1-2 (A)   反向穿过短接点
                                  ↓
J1-2 · ROW2 ← D5 ← K5 ← SW5 ← COL1 ← SW1 ← K1
~~~

原板 D1 的阴极朝 ROW1，不能从 ROW1 走回 K1。仅模拟短接 D1 就足以重现这条路径。恢复原接法后，按下的 1、2、5 各自仍可正常导通。页面的「查看网络和引脚」可核对完整路径。

## 复现

在仓库根目录运行，Python 3.9 及以上，无需额外依赖。

~~~sh
python3 -m keypath.matrix examples/matrix/Sugar16.net -r examples/matrix/layout.json -o build/normal.html
python3 -m keypath.matrix examples/matrix/Sugar16.net -r examples/matrix/layout.json --bridge D1 -o build/d1.html --json build/d1.json
python3 -m keypath.matrix examples/matrix/Sugar16.net -r examples/matrix/layout.json --bridge all -o docs/matrix.html
~~~

| 输入条件 | 检查组合 | 读数有误 | 预期退出码 |
| --- | ---: | ---: | ---: |
| 原始网表 | 65,536 | 0 | 0 |
| 只短接 D1 | 65,536 | 19,759 | 1 |
| 短接全部二极管 | 65,536 | 63,436 | 1 |

短接是检测器注入的对照条件，不改工程。可重复传入 `--bridge D1 --bridge D2`。对照模式同时检查原网表，任一方案出现偏差就返回 1。无法确定元件方向或规则不完整时返回 2。持续集成中用 `python3 verify.py` 核对预期故障和原板结果。

本地安装嘉立创 EDA 专业版并配置 CLI 后也可以直接读工程。

~~~sh
python3 -m keypath.matrix "examples/matrix/方糖16/方糖16.eprj3" -r examples/matrix/layout.json -o build/board.html
~~~

## 换自己的板子

1. 导出 Protel2 网表。将 [layout.json](layout.json) 复制到自己的目录。按控制器扫描顺序填写 rows、columns 的接插件引脚。工具从引脚取实际网络，不依赖 ROW1 等网络名。
2. keys 按预期物理布局逐行填写开关位号。它决定“按下哪个键应该看到什么”，不会从布线反推预期。这样才能看出接反排线等问题。
3. diodes 填全部二极管位号。方向取自网表中的 A/K 或 +/- 引脚标记。没有二极管时用空数组。unused 只填与扫描电路隔离的接插件引脚。方糖16的 J1-5、J2-1 共地，与按键支路隔离。
4. 对照 JSON 中 runs 的 counts 和 examples。每个按键数量保留一种出错示例，按按键数升序排列。ghost 是多读，missing 是漏读，同一组合可能两者都有。path 给出一条最短导通路径，reverse_probe 仅供反查极性，不代表正向导通。

## 检查边界

支持最多 16 个常开双脚开关、32 颗双脚二极管和独立行列端子，须提供完整矩形键位表。每个组合从各列沿闭合开关和二极管允许的方向搜索可达行。未建模的元件、行列端子直接短接、极性不明等情况需要人工确认。计算规模随按键数指数增长。

全部按法等权枚举，统计数不能当成实际打字误触概率。结果为理想通断模型，未打板测量，不含电压降、漏电、消抖、扫描时序和固件防串键策略。

## 从一次读数反查

`keypath.matrix.diagnose(board, mask, observed)` 按行优先编码，最低位对应第一个键。方糖16中，按键 1、2、5 对应 19，若多读了 6，读数为 51。可以在已解析的网表上直接调用，无需枚举整张键盘。

~~~python
import json
from pathlib import Path
from keypath.matrix import layout, diagnose

base = Path("examples/matrix")
board = layout((base / "Sugar16.net").read_text(encoding="utf-8"),
               json.loads((base / "layout.json").read_text(encoding="utf-8")))
assert diagnose(board, 19, 51) == {"matches_original": False, "candidates": ["D1"]}
~~~

先对比原网表。若一致，单次读数无法证实某个短接。若不一致，逐颗加入反向边，再比较全部读数。相同结果可能对应多个候选，也可能无法用单颗短接解释。网页手动输入与上方模拟读数分开计算，不会改变全组合统计。JSON 里每个示例的 `diagnosis` 有同样的两个字段。
