from __future__ import annotations

"""Windows 进程与端口工具。

安全约定：只把「命令行里出现 index.mjs、且所在目录确实是 SnowLuma 实例」的
node.exe 视为 SnowLuma。绝不按映像名批量结束 node.exe —— 本机还有 qoder、
联想 AIAgent 等其它 node 进程，它们不在本插件的操作范围内。
"""

import json
import os
import re
import socket
import subprocess
from dataclasses import dataclass
from pathlib import Path

IS_WINDOWS = os.name == "nt"

# 给子进程一个隐藏控制台，避免 PowerShell / netstat 闪窗。
CREATE_NO_WINDOW = 0x08000000

# SnowLuma 实例目录里应当存在的标记文件；index.mjs 之外至少还要有一个，
# 避免把普通 Node 项目误认成 SnowLuma。
_MARKERS = ("launch.bat", "release.json", "package.json")


@dataclass
class NodeProcess:
    """一个 node.exe 进程。"""

    pid: int
    ppid: int
    command_line: str
    executable: str = ""
    script: str = ""
    folder: Path | None = None

    @property
    def is_snowluma(self) -> bool:
        folder = self.folder
        if folder is None:
            return False
        try:
            if not (folder / "index.mjs").is_file():
                return False
            return any((folder / name).is_file() for name in _MARKERS)
        except OSError:
            return False


def _no_window() -> int:
    return CREATE_NO_WINDOW if IS_WINDOWS else 0


def _decode(data: bytes) -> str:
    for encoding in ("utf-8", "mbcs", "gbk"):
        try:
            return data.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


def _split_script(command_line: str) -> tuple[str, str]:
    """从命令行里拆出 (executable, index.mjs 路径)。拆不出就返回空串。"""
    text = str(command_line or "").strip()
    if not text:
        return "", ""
    # 带引号的绝对路径优先。
    quoted = re.findall(r'"([^"]+)"', text)
    executable = quoted[0] if quoted else ""
    script = ""
    for token in quoted:
        if token.lower().endswith("index.mjs"):
            script = token
            break
    if not script:
        match = re.search(r"(\S*index\.mjs)", text, re.IGNORECASE)
        if match:
            script = match.group(1).strip('"')
    if not executable:
        # 没有引号时（路径无空格），命令行第一个 token 就是 node.exe。
        first = text.split(maxsplit=1)[0] if text.split() else ""
        if first.lower().endswith(".exe"):
            executable = first
    return executable, script


def _folder_for(executable: str, script: str) -> Path | None:
    """推断实例目录：脚本是绝对路径就直接用，否则退回 node.exe 所在目录。"""
    for raw in (script, executable):
        text = str(raw or "").strip().strip('"')
        if not text:
            continue
        try:
            path = Path(text)
        except (OSError, ValueError):
            continue
        if "index.mjs" in path.name.lower():
            path = path.parent
        if not path.is_absolute():
            continue
        try:
            if path.is_dir():
                return path.resolve()
        except OSError:
            continue
    return None


def list_node_processes() -> list[NodeProcess]:
    """列出本机 node.exe，带命令行和推断出的实例目录。"""
    if not IS_WINDOWS:
        return []
    script = (
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
        "Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | "
        "Select-Object ProcessId,ParentProcessId,CommandLine,ExecutablePath | "
        "ConvertTo-Json -Compress"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            timeout=25,
            creationflags=_no_window(),
        )
    except (OSError, subprocess.SubprocessError):
        return []
    text = _decode(result.stdout).strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if isinstance(data, dict):
        data = [data]
    processes: list[NodeProcess] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            pid = int(item.get("ProcessId") or 0)
            ppid = int(item.get("ParentProcessId") or 0)
        except (TypeError, ValueError):
            continue
        if not pid:
            continue
        command_line = str(item.get("CommandLine") or "")
        executable = str(item.get("ExecutablePath") or "")
        if "index.mjs" not in command_line.lower():
            # 不是 SnowLuma 形态的 node：只记录 pid，不推测目录。
            processes.append(
                NodeProcess(pid=pid, ppid=ppid, command_line=command_line, executable=executable)
            )
            continue
        exe, script = _split_script(command_line)
        folder = _folder_for(exe or executable, script)
        processes.append(
            NodeProcess(
                pid=pid,
                ppid=ppid,
                command_line=command_line,
                executable=executable or exe,
                script=script,
                folder=folder,
            )
        )
    return processes


def find_snowluma_processes(
    processes: list[NodeProcess] | None = None,
) -> list[NodeProcess]:
    """只返回能确认属于某个 SnowLuma 实例的进程。"""
    items = list_node_processes() if processes is None else list(processes)
    found: list[NodeProcess] = []
    for item in items:
        if item.is_snowluma:
            found.append(item)
    return found


def process_alive(pid: int) -> bool:
    if not IS_WINDOWS or not pid:
        return False
    try:
        result = subprocess.run(
            ["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"],
            capture_output=True,
            timeout=10,
            creationflags=_no_window(),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    text = _decode(result.stdout)
    return str(int(pid)) in text


def terminate_process_tree(pid: int) -> bool:
    """结束一个已确认的 SnowLuma 进程树。"""
    if not IS_WINDOWS or not pid:
        return False
    try:
        result = subprocess.run(
            ["taskkill", "/PID", str(int(pid)), "/T", "/F"],
            capture_output=True,
            timeout=15,
            creationflags=_no_window(),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def port_open(host: str, port: int, timeout: float = 0.35) -> bool:
    if not host or not port:
        return False
    try:
        with socket.create_connection((str(host), int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def pids_listening_on(port: int) -> set[int]:
    """返回监听指定 TCP 端口的进程号集合。"""
    if not IS_WINDOWS or not port:
        return set()
    try:
        result = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            capture_output=True,
            timeout=15,
            creationflags=_no_window(),
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    found: set[int] = set()
    suffix = f":{int(port)}"
    for line in _decode(result.stdout).splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[0].upper() != "TCP":
            continue
        if parts[3].upper() != "LISTENING":
            continue
        if not parts[1].endswith(suffix):
            continue
        try:
            found.add(int(parts[4]))
        except ValueError:
            continue
    return found


def wait_port_closed(host: str, port: int, timeout: float = 8.0) -> bool:
    import time

    deadline = time.monotonic() + max(0.0, timeout)
    while time.monotonic() < deadline:
        if not port_open(host, port, timeout=0.3):
            return True
        time.sleep(0.35)
    return not port_open(host, port, timeout=0.3)
