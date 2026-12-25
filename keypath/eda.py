"""嘉立创 EDA 专业版 4.1.140，独立无界面会话，只处理临时副本。"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def call(exe, *args):
    try:
        run = subprocess.run([exe, *args], capture_output=True, timeout=115)
        reply = json.loads(run.stdout.decode("utf-8-sig"))
    except (UnicodeError, ValueError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"EDA {args[0]} 未返回有效结果，请检查客户端和命令行版本") from error
    if not reply.get("ok") or run.returncode:
        raise ValueError(f"EDA {args[0]} 失败：{str(reply.get('error'))[:240]}")
    return reply["value"]


OPEN = """
let project;
for(let attempt=0;attempt<100;attempt++) {
  project=await eda.dmt_Project.getCurrentProjectInfo();
  if(project?.data?.some(b=>b.schematic?.page?.length)) break;
  await new Promise(resolve=>setTimeout(resolve,200));
}
if(!project?.data) throw Error('未加载工程，请确认 CLI 版本与工程文件');
const sheets = project.data.filter(b => b.schematic).map(b => b.schematic);
if (sheets.length !== 1 || sheets[0].page.length !== 1)
  throw Error('请提供单原理图、单图页的工程，或导出 Protel2 网表');
const page = sheets[0].page[0];
const tab = await eda.dmt_EditorControl.openDocument(page.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 15000);
const stable = await eda.sch_Document.waitForAllDocsConsistent({timeoutMs: 15000});
if (!stable.ok) throw Error('图纸尚未同步');
"""
EXPORT = """
const file = await eda.sch_ManufactureData.getNetlistFile('KeyPath','Protel2');
return await file.text();
"""


def export(project, cli=None):
    project = Path(project).resolve(strict=True)
    exe = cli or os.getenv("JLCEDA_CLI") or shutil.which("easyeda-pro") or shutil.which("LCEDA-Pro")
    if not exe:
        raise ValueError("请用 --cli 指定嘉立创 EDA 专业版 CLI，或者直接传入 .net 文件")
    if project.suffix.lower() != ".eprj3" or not (project.parent / "sch").is_dir():
        raise ValueError("请选择含 sch 子目录的文件夹工程内的 .eprj3 文件")
    with tempfile.TemporaryDirectory(prefix="keypath-") as tmp:
        root = Path(tmp) / project.parent.name
        root.mkdir()
        shutil.copyfile(project, root / project.name)
        for folder in ("sch", "pcb", "panel"):
            src = project.parent / folder
            if not src.is_dir():
                continue
            if src.is_symlink() or any(p.is_symlink() for p in src.rglob("*")):
                raise ValueError("工程包含符号链接，请改用导出的网表")
            shutil.copytree(src, root / folder)
        copy = root / project.name
        code = Path(tmp) / "read.js"
        code.write_text(OPEN + EXPORT, encoding="utf-8")
        session = call(exe, "open", "--headless", "--mode", "half_offline", "--path", str(copy))
        if not session.get("headless") or Path(session["path"]).resolve() != copy.resolve():
            raise ValueError("意外的会话，已停止")
        sid = session["sessionId"]
        try:
            data = call(exe, "invoke", "--session", sid, "--code-file", str(code), "--timeout", "90000")
            if not isinstance(data, str) or not data.startswith("PROTEL NETLIST 2.0"):
                raise ValueError("未导出有效的 Protel2 网表")
            return data
        finally:
            call(exe, "session", "close", "--session", sid)
