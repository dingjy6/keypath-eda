# 按键接对了吗？ · KeyPath

#嘉立创EDA AI生态热身赛

[试按方糖16](https://dingjy6.github.io/keypath-eda/matrix.html) · [双键灯演示视频](https://dingjy6.github.io/keypath-eda/) · [验收表](ACCEPTANCE.md) · [自动测试](https://github.com/dingjy6/keypath-eda/actions/workflows/test.yml)

在嘉立创 EDA 里把线连好，按键就一定能按预期工作吗？KeyPath 读取专业版文件夹工程或导出的 Protel2 网表，逐一检查按键组合。出错时可以看到哪些按键多读或漏读，以及电流经过的位号、引脚和网络。

## 先试 4 × 4 键盘

按住 1、2、5，为什么会读出 6？打开[交互报告](https://dingjy6.github.io/keypath-eda/matrix.html)，在短接模型中沿橙色的 D1 反查。切回「原网表」，刚才的三个键保持按下，6 消失了。

手里已有控制器的读数？在按键区点出实际按下的键，展开「输入控制器读数，单独比对」，在小键盘里选中控制器读到的全部键。工具从原网表出发，逐颗模拟短接，看谁能单独复现**整组**读数。比如按 6、7、10，读到 6、7、10、11，会列出 D6。再多选 12，D6 就无法解释所有读数。数据留在浏览器内。

[![方糖16串键报告中，SW6 被误读，路径反向经过 D1](docs/matrix.png)](https://dingjy6.github.io/keypath-eda/matrix.html)

在方糖16的原始网表中，65,536 种按法都符合预期。模拟只短接 D1 时，有 19,759 种读错。全部短接时有 63,436 种读错。这里统计理想通路，不代表实物测试或日常打字概率。[换板配置、故障注入和模型说明](examples/matrix/README.md)

~~~sh
python3 -m keypath.matrix examples/matrix/Sugar16.net -r examples/matrix/layout.json -o build/normal.html
~~~

## 三分钟复现

安装 Python 3.9 或更高版本。不需要 pip、登录或大模型密钥。下载仓库 ZIP 解压后进入根目录，或运行以下命令。Windows 下可将 `python3` 换成 `py -3`。

~~~sh
git clone https://github.com/dingjy6/keypath-eda.git
cd keypath-eda
python3 verify.py
python3 -m unittest discover -s tests -v
~~~

第一条命令检查双键灯三份网表和方糖16三种接线条件，核对报告与代码是否同步。第二条运行单元测试。两个命令都应返回 0。有 Node.js 时可执行 `node tests/report.cjs`，核对离线网页和 Python 的分类统计。

## 再试双键确认灯

要求两个人同时按住灯才亮。把开关接成并联，单按一边就亮。将 LED 接反，两个键都按下也不亮。三张图在 EDA 的规则检查中都没有告警。[试按两个开关](https://dingjy6.github.io/keypath-eda/report.html)

想看每条路径，可逐个执行以下三例，双击生成的 HTML。也可直接打开仓库里的 [docs/report.html](docs/report.html)，在浏览器中离线切换工程、筛选异常、试按各键。

~~~sh
python3 -m keypath examples/series.net   -r examples/rule.json -o build/series.html
python3 -m keypath examples/parallel.net -r examples/rule.json -o build/parallel.html
python3 -m keypath examples/reverse.net  -r examples/rule.json -o build/reverse.html
~~~

| 工程 | 都松开 | 只按 SW1 | 只按 SW2 | 两个都按 | 预期退出码 |
|---|---|---|---|---|---|
| series 串联 | 灭 | 灭 | 灭 | 亮 | 0 |
| parallel 并联 | 灭 | **误亮** | **误亮** | 亮 | 1 |
| reverse 灯接反 | 灭 | 灭 | 灭 | **应亮未亮** | 1 |

**退出码**　0 表示全部符合，1 表示查出行为偏差，2 表示输入、工程或电路需要人工确认。并联和反接示例特意保留故障，所以直接检查它们返回 1。传入多个文件时取最高值。加 `--json build/trace.json` 可保存机器可读结果。

## 直接打开嘉立创 EDA 工程

安装[嘉立创 EDA 专业版](https://pro.lceda.cn/)及其官方 CLI，先确认可在本机使用 `open`、`invoke` 和 `session`。在 macOS 专业版 4.1.140 上实测。若命令已在 PATH 且命名为 `easyeda-pro` 或 `LCEDA-Pro`，直接运行下面两条命令。否则给两条命令分别加上 `--cli "可执行文件的完整路径"`，或设置环境变量 `JLCEDA_CLI`。

~~~sh
python3 verify.py --live
python3 -m keypath -r examples/rule.json examples/series/series.eprj3 examples/parallel/parallel.eprj3 examples/reverse/reverse.eprj3 -o build/all.html --json build/live.json
~~~

第一条应输出三次“工程与网表一致”。第二条会生成视频中的交互报告，预期退出码为 1。可切换到 `parallel.eprj3`，点“只看异常”，对照 **SW1-2 → R1-2** 这一段。它在 BOTH 网络中直接通到电阻，没经过 SW2。切到串联工程，SW1-2 则必须先经过 KEYS 网络接入 SW2-1。

输入需是已保存的单原理图、单图页文件夹工程，保留同目录下的 `sch` 等子目录。程序将工程复制到临时目录，通过官方 CLI 的半离线无界面会话等候图纸就绪，导出 Protel2，然后关闭本次会话。它不改原图。若仅做离线检查，可从 EDA 导出 Protel2 格式的 .net 文件使用。

## 换成你的电路

复制 [examples/rule.json](examples/rule.json)，按网表上的实际位号和引脚号修改。适合单路直流指示灯、常开或常闭双脚触点与电阻。

~~~json
{
  "supply": ["J1-1", "J1-2"],
  "led": ["D1-1", "D1-2"],
  "switches": {"SW1": "NO", "SW2": "NO"},
  "resistors": ["R1"],
  "expect": "SW1 and SW2"
}
~~~

- `supply` 依次填同一接插件的电源正、负引脚。`led` 按阳极、阴极填写，先核对元件定义。程序也会检查网表中的显式 + / − 标记，缺少标记时以填写的顺序为准。
- `switches` 接受 1 至 8 个双脚触点，NO 常开，NC 常闭。`expect` 中变量为真表示按下，支持 `and`、`or`、`not` 和括号。例如把 SW2 设为 NC，并将条件改为 `SW1 and not SW2`，串联样例便应只有单按 SW1 时亮。
- `resistors` 列出电阻位号。所有器件都要归类，未声明的器件、引脚不全或极性冲突会进入“待确认”。不要把未知器件当作电阻。
- 报告包含网络名称、器件位号和条件。分享自己的报告前检查是否含有工程私密信息。

## 双键灯的判断方法和边界

把等电位网络看成节点，每种按法下只连接闭合的开关和电阻。先拿掉 LED 检查两条电源轨是否已经连通。存在分流或短接时保留路径并要求人工复核。否则分别寻找正端到阳极、阴极到负端的最短路径。两段都成立才判为正向导通，反向试探只能用于指出极性问题。每个状态展示一条可核对的路径，同一状态可能还有其他通路。

最多 64 个器件。亮灭只表示理想连接关系，未计算电流、阻值、亮度、时序、触点抖动或安全性。多电源、多灯、晶体管、继电器及复杂支路超出本版范围。工具不替代电气设计审查、仿真或实物测试。

## 来源与许可

本项目由 Codex 协助开发、测试及制作演示。检查器运行时不接入大模型。源码采用 [MIT](LICENSE)。样例基于自制双键灯和方糖16工程，含 EDA 工程自带的元件库符号、元件资料和图框，相关权利归各自权利人。仓库不附带嘉立创 EDA 可执行文件。
