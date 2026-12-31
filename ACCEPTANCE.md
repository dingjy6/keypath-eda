# 验收表 · 按键接对了吗？

[项目演示](https://dingjy6.github.io/keypath-eda/) · [试按实例](https://dingjy6.github.io/keypath-eda/report.html) · [安装与完整命令](README.md)

2026 年 12 月 25 日，macOS、Python 3.9.6、嘉立创 EDA 专业版 4.1.140。三份工程采用相同的位号、器件和业务条件。每份原理图在专业版规则检查中均返回空告警列表。

| 立项目标 | 操作与证据 | 实测结果 |
|---|---|---|
| 接入专业版 | [工程导出](keypath/eda.py) · `python3 verify.py --live` | 在工程副本上重新导出，三份工程与仓库网表的引脚映射、状态和路径逐一相同 |
| 设置亮灯条件 | [条件文件](examples/rule.json) · [输入检查](keypath/netlist.py) | 两个常开按键同时按下才应导通。另测常闭、或条件和非法表达式 |
| 串联通过 | [series](examples/series) · [网表](examples/series.net) | 4/4 符合。两个按键同时按下，SW1-2 经 KEYS 接 SW2-1 |
| 并联误亮 | [parallel](examples/parallel) · [网表](examples/parallel.net) | 2/4 符合。单按 SW1，SW1-2 在 BOTH 网络直接通到 R1-2，绕过 SW2。单按 SW2 同理 |
| LED 极性接反 | [reverse](examples/reverse) · [网表](examples/reverse.net) | 3/4 符合。两键按下时，从 R1-1 先到 D1-2 阴极，反向试探能抵达负端，正向不通 |
| 修正后复查 | 把反接或并联图恢复到 series 的接法，使用同一份规则再查 | 基准串联工程 0 项偏差，未放宽预期条件 |
| 信息缺失、未知元件 | [自动测试](tests/test_keypath.py) 的 test_missing_role、test_ambiguous_led、test_bypass | 提示待确认，退出码 2。明确报告未归类的 R1、极性不符的 D1 或绕过 LED 的支路 |
| 交付与复现 | [报告](docs/report.html) · [实测输出](evidence/run.txt) · [CI](https://github.com/dingjy6/keypath-eda/actions) | 网页直接打开，可筛选、切换状态和看引脚。命令行和 JSON 可独立使用 |

## 12 月 30 日新增 · 方糖16矩阵键盘

使用嘉立创 EDA 专业版 4.1.140 从 [方糖16工程](examples/matrix/方糖16/) 的临时副本导出网表。34 个元件、74 个引脚、25 个网络。工程与随附网表的引脚连接、键位与二极管方向一致。[试按](https://dingjy6.github.io/keypath-eda/matrix.html) · [复现命令](examples/matrix/README.md)

| 检查目标 | 方法 | 结果 |
| --- | --- | --- |
| 复现最小串键 | 将全部二极管模拟短接，依次增加按键数 | 0 到 2 键无误读。三键组合中 144 / 560 误读，首例为按 1、2、5 多读 6 |
| 定位并隔离 | 从 COL2 到 ROW2 追踪，单独短接 D1 | 反向经过 D1-1 到 D1-2，仍然复现。单点短接的全部读数通过独立逻辑核验 |
| 复查原图 | 去掉所有模拟短接，重新枚举 | 65,536 种按法，0 种误读，0 种漏读 |
| 异常输入 | 对调接插件、交换 D1 极性、移除极性标识 | 识别错位及漏读。标识缺失时返回待确认 |
| 交互报告 | Node.js 独立执行网页扫描逻辑 | 核对短接和原板两组结果，按键数、误读和漏读分类统计与 Python 一致 |

## 12 月 31 日新增 · 比对控制器读数

打开[交互报告](https://dingjy6.github.io/keypath-eda/matrix.html)，点击「全部松开」，在上方选中实际按键，展开「输入控制器读数，单独比对」。在下方选中读到的所有键。首次展开会复制模拟读数，之后可手动重置。

| 按下 | 读到 | 单颗短接排查的预期结果 |
| --- | --- | --- |
| 1、2、5 | 1、2、5、6 | 仅短接 D1 就能复现 |
| 6、7、10 | 6、7、10、11 | 仅短接 D6 就能复现 |
| 6、7、10 | 6、7、10 | 与原网表一致，这次按法无法分辨故障 |
| 6、7、10 | 6、7、10、11、12 | 没有一颗能单独解释整组读数 |

以上为理想通路分析，未做物理短接或打板测试。

## 如何复查

在项目根目录执行 `python3 verify.py` 和 `python3 -m unittest discover -s tests -v`，无须账户或外部包。安装本地 CLI 后再运行 `python3 verify.py --live`。GitHub Actions 只使用随仓库提供的真实网表，不安装专有客户端。示例不含模型调用。

## 范围

完成立项约定的简单直流回路检查。结果为理想开关条件下的正向导通见证，不含实际电压、电流、亮度或瞬态结论。服务于教学和初步复核，不用于安全认证。未验证 Windows 或 Linux 版 EDA 的工程导出。
