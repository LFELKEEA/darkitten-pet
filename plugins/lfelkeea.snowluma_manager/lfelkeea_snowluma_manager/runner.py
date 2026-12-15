from __future__ import annotations

"""启动与停止 SnowLuma 实例。

启动：node.exe index.mjs，工作目录为实例目录，隐藏控制台，日志追加到插件日志。
停止：只结束命令行能确认属于该实例的 node.exe，绝不按映像名误伤其它 node。
"""

import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from . import processes

IS_WINDOWS = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
SW_HIDE = 0

_MAX_LOG_BYTES = 4 * 1024 * 1024


class RunError(Exception):
    """启动失败。"""


@dataclass
class Started:
    pid: int
    log_path: Path


def _rotate(path: Path) -> None:
    try:
        if path.exists() and path.stat().st_size > _MAX_LOG_BYTES:
            backup = path.with_suffix(".1.log")
            backup.unlink(missing_ok=True)
            path.replace(backup)
    except OSError:
        pass


def node_command(instance: Path) -> str:
    """找可用的 node：实例自带优先，其次系统 PATH。"""
    local = Path(instance) / "node.exe"
    if local.is_file():
        return str(local)
    found = shutil.which("node")
    return found or ""


def start_instance(instance: Path, log_dir: Path) -> Started:
    """在后台启动实例，立即返回 PID。"""
    instance = Path(instance).resolve()
    if not (instance / "index.mjs").is_file():
        raise RunError("实例目录里没有 index.mjs")
    node = node_command(instance)
    if not node:
        raise RunError("没有 node.exe，也没有在 PATH 里找到 node；轻量版需要先安装 Node.js")
    log_path = Path(log_dir) / (instance.name.replace(" ", "_") + ".log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    _rotate(log_path)
    stream = log_path.open("a", encoding="utf-8", errors="replace", buffering=1)
    try:
        stream.write(
            f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} 由 SnowLuma 管理器启动 =====\n"
        )
        stream.flush()
        kwargs: dict = {}
        if IS_WINDOWS:
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = SW_HIDE
            kwargs["startupinfo"] = startup
            kwargs["creationflags"] = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True
        try:
            proc = subprocess.Popen(
                # 用绝对路径，进程枚举时才能从命令行反推出实例目录。
                [node, str(instance / "index.mjs")],
                cwd=str(instance),
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
                **kwargs,
            )
        except OSError as exc:
            raise RunError(f"启动失败：{exc}") from exc
    finally:
        stream.close()
    return Started(pid=int(proc.pid), log_path=log_path)


def wait_ready(host: str, port: int, timeout: float = 45.0) -> bool:
    """等待 WebUI 端口就绪。"""
    deadline = time.monotonic() + max(0.0, timeout)
    while time.monotonic() < deadline:
        if processes.port_open(host, port, timeout=0.5):
            return True
        time.sleep(0.6)
    return processes.port_open(host, port, timeout=0.5)


def instance_processes(instance: Path) -> list[processes.NodeProcess]:
    """重新枚举并只返回属于该实例的进程。"""
    instance = Path(instance).resolve()
    result = []
    for proc in processes.find_snowluma_processes():
        if proc.folder is None:
            continue
        try:
            if proc.folder.resolve() == instance:
                result.append(proc)
        except OSError:
            continue
    return result


def stop_instance(instance: Path, host: str = "", port: int = 0, timeout: float = 8.0) -> tuple[bool, str]:
    """停止实例的所有进程，并等待端口释放。

    返回 (是否成功, 说明)。没有任何进程时返回 (True, "不在运行")。
    """
    targets = instance_processes(instance)
    if not targets:
        return True, "实例不在运行"
    failed: list[int] = []
    for proc in targets:
        if not processes.terminate_process_tree(proc.pid):
            failed.append(proc.pid)
    if failed:
        return False, "没能结束进程：" + ", ".join(str(pid) for pid in failed)
    if host and port:
        processes.wait_port_closed(host, port, timeout=timeout)
    return True, "已停止 " + ", ".join(str(proc.pid) for proc in targets)
