from __future__ import annotations

"""SnowLuma 实例发现与本地信息读取。

只读文件，不启动、不修改任何实例。进程信息由 processes 模块提供。
"""

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import processes

# 常见安装位置；用户也可以在设置里追加。
COMMON_CANDIDATES = (
    ("D:/SnowLuma", "D 盘"),
    ("C:/SnowLuma", "C 盘"),
    ("~/SnowLuma", "用户目录"),
    ("~/Desktop/SnowLuma", "桌面"),
    ("~/Downloads/SnowLuma", "下载目录"),
)

_ACCOUNT_RE = re.compile(r"^onebot_(\d{5,12})\.json$")
_INITIAL_PASSWORD_RE = re.compile(
    r"initial credentials:\s*user=([^\s]+)\s+password=([^\s]+)", re.IGNORECASE
)


@dataclass
class AccountInfo:
    """一个 QQ 账号的 OneBot 配置摘要。"""

    uin: str
    http_ports: list[int] = field(default_factory=list)
    ws_ports: list[int] = field(default_factory=list)
    has_token: bool = False
    report_urls: list[str] = field(default_factory=list)
    nickname: str = ""
    online: bool = False

    def summary(self) -> str:
        parts = [self.uin]
        if self.nickname:
            parts.append(self.nickname)
        if self.http_ports:
            parts.append("HTTP " + "/".join(str(port) for port in self.http_ports))
        if self.ws_ports:
            parts.append("WS " + "/".join(str(port) for port in self.ws_ports))
        if self.has_token:
            parts.append("已配 Token")
        return " · ".join(parts)


@dataclass
class InstanceInfo:
    """一个 SnowLuma 实例。"""

    path: Path
    version: str = ""
    webui_host: str = "127.0.0.1"
    webui_port: int = 5099
    has_node_exe: bool = False
    accounts: list[AccountInfo] = field(default_factory=list)
    consent: bool = False
    discovered_by: str = ""
    running_pids: list[int] = field(default_factory=list)
    pid_on_webui: int = 0
    webui_owned: bool = False
    node_on_path: bool = False

    @property
    def running(self) -> bool:
        # 端口被别的进程占着不算本实例在运行。
        return bool(self.running_pids) or (self.webui_owned and bool(self.pid_on_webui))

    @property
    def webui_url(self) -> str:
        return f"http://{self.webui_host}:{self.webui_port}/"

    @property
    def launch_log(self) -> Path:
        return self.path / "launch.log"

    @property
    def can_run(self) -> bool:
        """有 node.exe 或系统 PATH 里有 node，才能启动。"""
        return self.has_node_exe or self.node_on_path

    def title(self) -> str:
        return f"SnowLuma {('v' + self.version) if self.version else '(版本未知)'}"


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def read_version(folder: Path) -> str:
    """优先 release.json，其次 package.json。"""
    for name in ("release.json", "package.json"):
        data = _read_json(folder / name)
        version = str(data.get("version") or "").strip()
        if version:
            return version
    return ""


def read_runtime(folder: Path) -> tuple[str, int]:
    data = _read_json(folder / "config" / "runtime.json")
    host = str(data.get("webuiHost") or "127.0.0.1")
    try:
        port = int(data.get("webuiPort") or 5099)
    except (TypeError, ValueError):
        port = 5099
    return host, port


def read_accounts(folder: Path) -> list[AccountInfo]:
    """读取 config/onebot_<uin>.json 里的账号与端口信息。"""
    accounts: list[AccountInfo] = []
    config_dir = folder / "config"
    try:
        files = sorted(config_dir.glob("onebot_*.json"))
    except OSError:
        return accounts
    for file in files:
        match = _ACCOUNT_RE.match(file.name)
        if not match:
            continue
        data = _read_json(file)
        networks = data.get("networks") if isinstance(data.get("networks"), dict) else {}
        info = AccountInfo(uin=match.group(1))
        for key, target in (("httpServers", info.http_ports), ("wsServers", info.ws_ports)):
            for server in networks.get(key) or []:
                if not isinstance(server, dict):
                    continue
                try:
                    port = int(server.get("port") or 0)
                except (TypeError, ValueError):
                    port = 0
                if port:
                    target.append(port)
                if str(server.get("accessToken") or "").strip():
                    info.has_token = True
        for client in networks.get("httpClients") or []:
            if isinstance(client, dict):
                url = str(client.get("url") or "").strip()
                if url:
                    info.report_urls.append(url)
                if str(client.get("accessToken") or "").strip():
                    info.has_token = True
        accounts.append(info)
    return accounts


def read_consent(folder: Path) -> bool:
    data = _read_json(folder / "config" / "consent.json")
    if not data:
        return False
    for key in ("accepted", "agreed", "consent", "eulaAccepted"):
        if data.get(key) is True:
            return True
    # 有些版本记录 acceptedAt / version 等字段，只要非空就视为已同意。
    return bool(data.get("acceptedAt") or data.get("version"))


def read_initial_password(folder: Path) -> str:
    """从 launch.log 里提取初始 WebUI 密码（改过密码后通常已失效）。"""
    log = folder / "launch.log"
    try:
        # 只读尾部，日志可能很大。
        size = log.stat().st_size
        with log.open("rb") as stream:
            stream.seek(max(0, size - 256 * 1024))
            text = stream.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    matches = _INITIAL_PASSWORD_RE.findall(text)
    return matches[-1][1] if matches else ""


def inspect(folder: Path, discovered_by: str = "") -> InstanceInfo | None:
    """检查一个目录是不是 SnowLuma 实例，是就返回摘要。"""
    try:
        folder = Path(folder).expanduser()
        if not folder.is_dir():
            return None
        if not (folder / "index.mjs").is_file():
            return None
    except OSError:
        return None
    if not any((folder / name).is_file() for name in ("release.json", "package.json", "launch.bat")):
        return None
    host, port = read_runtime(folder)
    return InstanceInfo(
        path=folder.resolve(),
        version=read_version(folder),
        webui_host=host,
        webui_port=port,
        has_node_exe=(folder / "node.exe").is_file(),
        accounts=read_accounts(folder),
        consent=read_consent(folder),
        discovered_by=discovered_by,
    )


def qq_bridge_settings(data_dir: Path) -> dict:
    """读取桌宠配置里 QQ 桥接插件的设置，用来发现它配置过的实例目录。"""
    config = _read_json(Path(data_dir) / "config.json")
    plugins = config.get("plugins") if isinstance(config.get("plugins"), dict) else {}
    settings = plugins.get("settings") if isinstance(plugins.get("settings"), dict) else {}
    value = settings.get("lfelkeea.qq_bridge")
    return value if isinstance(value, dict) else {}


def candidate_paths(
    data_dir: Path,
    extra_paths: list[str] | None = None,
    download_dir: str = "",
    processes_list: list[processes.NodeProcess] | None = None,
) -> list[tuple[Path, str]]:
    """汇总所有要扫描的目录，返回 (路径, 来源) 列表并去重。"""
    seen: set[str] = set()
    result: list[tuple[Path, str]] = []

    def add(raw: object, source: str) -> None:
        text = str(raw or "").strip().strip('"').strip("'")
        if not text:
            return
        try:
            path = Path(text).expanduser()
        except (OSError, ValueError):
            return
        key = str(path).lower()
        if key in seen:
            return
        seen.add(key)
        result.append((path, source))

    for item in extra_paths or []:
        add(item, "设置")
    if download_dir:
        add(download_dir, "下载目录")
    add(Path(data_dir) / "snowluma", "桌宠目录")
    for raw, label in COMMON_CANDIDATES:
        add(raw, label)
    for name in ("snowluma_dir", "snowluma_path"):
        add(qq_bridge_settings(data_dir).get(name), "QQ 桥接")
    for item in processes_list if processes_list is not None else processes.list_node_processes():
        if item.folder is not None:
            add(item.folder, "运行中的进程")
    return result


def discover(
    data_dir: Path,
    extra_paths: list[str] | None = None,
    download_dir: str = "",
    processes_list: list[processes.NodeProcess] | None = None,
) -> list[InstanceInfo]:
    """扫描并返回所有实例，附带运行状态。"""
    items = processes.list_node_processes() if processes_list is None else list(processes_list)
    snowluma_procs = [item for item in items if item.is_snowluma]
    by_pid = {item.pid: item for item in items}
    instances: list[InstanceInfo] = []
    seen: set[str] = set()
    for path, source in candidate_paths(data_dir, extra_paths, download_dir, items):
        info = inspect(path, source)
        if info is None:
            continue
        key = str(info.path).lower()
        if key in seen:
            continue
        seen.add(key)
        instances.append(info)

    node_on_path = bool(_which_node())
    for info in instances:
        info.node_on_path = node_on_path
        for proc in snowluma_procs:
            if proc.folder is None:
                continue
            try:
                if proc.folder.resolve() == info.path:
                    info.running_pids.append(proc.pid)
            except OSError:
                continue
        pids = processes.pids_listening_on(info.webui_port)
        if pids:
            info.pid_on_webui = sorted(pids)[0]
            owner = by_pid.get(info.pid_on_webui)
            if owner is not None and owner.is_snowluma and owner.folder is not None:
                try:
                    info.webui_owned = owner.folder.resolve() == info.path
                except OSError:
                    info.webui_owned = False
            if info.webui_owned and info.pid_on_webui not in info.running_pids:
                info.running_pids.append(info.pid_on_webui)
    return instances


def _which_node() -> str:
    import shutil

    return shutil.which("node") or ""


def grouped_accounts(instances: list[InstanceInfo]) -> dict[str, list[str]]:
    """统计每个实例的账号，用于总览。"""
    result: dict[str, list[str]] = {}
    for info in instances:
        result[str(info.path)] = [account.uin for account in info.accounts]
    return result
