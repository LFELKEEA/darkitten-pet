from __future__ import annotations

"""SnowLuma 账号发现与事件上报自动配置。

扫描 ``<SnowLuma>/config/onebot_<uin>.json``，优先选择正在运行、且能用
配置里的 accessToken 通过 OneBot HTTP 认证的账号；SnowLuma 没在运行时，
按最近一次登录日志和数据文件时间选择账号。

确定账号后，把本插件的事件接收地址写进该账号的 ``networks.httpClients``，
必要时补一个 HTTP 服务（httpServers）。所有写入都会先备份原文件。
"""

import json
import re
import socket
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .onebot import OneBotClient
from .snowluma import port_open

ACCOUNT_FILE_RE = re.compile(r"^onebot_(\d+)\.json$")
SESSION_RE = re.compile(r"session started:\s*UIN=(\d+)")
DEFAULT_CLIENT_NAME = "qq-bridge"
DEFAULT_TCP_TIMEOUT = 0.3
MAX_ERROR_CHARS = 180
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "0.0.0.0", "::", ""}


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _normalize_path(value: Any) -> str:
    text = str(value or "/").strip() or "/"
    if not text.startswith("/"):
        text = "/" + text
    return text.rstrip("/") or "/"


def _connect_host(host: str) -> str:
    value = str(host or "").strip()
    if value in ("", "0.0.0.0", "::", "[::]"):
        return "127.0.0.1"
    return value


def _server_endpoints(networks: dict[str, Any]) -> list[tuple[str, int]]:
    """账号自己会监听的 HTTP 地址，用来识别指向 SnowLuma 自身的上报项。"""
    items = networks.get("httpServers")
    endpoints: list[tuple[str, int]] = []
    if not isinstance(items, list):
        return endpoints
    for entry in items:
        if not isinstance(entry, dict) or entry.get("enabled") is False:
            continue
        port = _as_int(entry.get("port"))
        if not 0 < port < 65536:
            continue
        endpoints.append((_connect_host(entry.get("host")), port))
    return endpoints


def _matches_endpoint(url: str, endpoints: list[tuple[str, int]]) -> bool:
    """上报地址是否落在 SnowLuma 自己的 HTTP 服务上（会形成回环）。"""
    try:
        parsed = urlsplit(str(url or "").strip())
        port = parsed.port
    except ValueError:
        return False
    if not port:
        return False
    host = (parsed.hostname or "").strip().lower()
    for server_host, server_port in endpoints:
        if server_port != port:
            continue
        target = server_host.lower()
        if host == target:
            return True
        if host in LOOPBACK_HOSTS and target in LOOPBACK_HOSTS:
            return True
    return False


def build_base_url(host: str, port: int, path: Any = "/") -> str:
    """拼 OneBot 基址；监听在 0.0.0.0 时改用 127.0.0.1 连接。"""
    value = _connect_host(host)
    if ":" in value and not value.startswith("["):
        value = f"[{value}]"
    suffix = _normalize_path(path)
    if suffix == "/":
        suffix = ""
    return f"http://{value}:{int(port)}{suffix}"


def event_url(host: str, port: int, path: Any = "/onebot") -> str:
    """本插件事件接收地址，供 SnowLuma 的 httpClients 使用。"""
    return build_base_url(host, port, path)


def port_is_free(host: str, port: int) -> bool:
    if not port:
        return False
    bind_host = str(host or "127.0.0.1").strip() or "127.0.0.1"
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind((bind_host, int(port)))
        return True
    except (OSError, ValueError):
        return False


def pick_free_port(preferred: int = 3000, avoid: set[int] | None = None) -> int:
    """给自动补的 SnowLuma HTTP 服务找一个本机空闲端口。"""
    blocked = set(avoid or ())
    candidates: list[int] = []
    if 0 < int(preferred or 0) < 65536:
        candidates.append(int(preferred))
    candidates.extend(range(3000, 3021))
    for port in candidates:
        if port in blocked:
            continue
        if port_is_free("127.0.0.1", port):
            return port
    return 0


@dataclass
class HttpServer:
    host: str
    port: int
    path: str
    token: str
    index: int = -1

    @property
    def connect_host(self) -> str:
        return _connect_host(self.host)

    @property
    def base_url(self) -> str:
        return build_base_url(self.connect_host, self.port, self.path)

    @property
    def label(self) -> str:
        suffix = "" if _normalize_path(self.path) == "/" else _normalize_path(self.path)
        return f"{self.connect_host}:{self.port}{suffix}"


@dataclass
class Account:
    uin: str
    config_path: Path
    servers: list[HttpServer] = field(default_factory=list)
    http_clients: list[dict[str, Any]] = field(default_factory=list)
    last_active: float = 0.0
    live: bool = False
    server: HttpServer | None = None
    nickname: str = ""
    error: str = ""
    # SnowLuma 自己会监听的端口（HTTP/WS），插件的事件服务必须避开。
    reserved_ports: set[int] = field(default_factory=set)

    def describe(self) -> str:
        name = f"{self.nickname}（{self.uin}）" if self.nickname else self.uin
        return f"{name} · {self.server.label}" if self.server is not None else name


@dataclass
class Detection:
    folder: Path
    account: Account | None
    accounts: list[Account]
    live: bool
    message: str


@dataclass
class ConfigureResult:
    server: HttpServer | None
    changed: bool
    created_server: bool
    token: str
    backup: Path | None = None
    message: str = ""


def _last_active(folder: Path, uin: str, config_path: Path) -> float:
    newest = 0.0
    try:
        newest = config_path.stat().st_mtime
    except OSError:
        pass
    data_dir = folder / "data" / uin
    if not data_dir.is_dir():
        return newest
    for name in (
        "messages.db",
        "messages.db-wal",
        "messages.db-shm",
        "snowluma_identity.db",
        "snowluma_identity.db-wal",
        "reactions.db",
        "reactions.db-wal",
        "reactions.db-shm",
    ):
        try:
            newest = max(newest, (data_dir / name).stat().st_mtime)
        except OSError:
            continue
    return newest


def latest_session_uin(folder: Path) -> str:
    """从 SnowLuma 日志尾部找最近一次登录的 UIN。"""
    log_dir = folder / "logs"
    if not log_dir.is_dir():
        return ""
    try:
        files = sorted(
            (path for path in log_dir.glob("snowluma-*.log") if path.is_file()),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )[:3]
    except OSError:
        return ""
    for path in files:
        try:
            size = path.stat().st_size
            with path.open("rb") as stream:
                if size > 262144:
                    stream.seek(size - 262144)
                text = stream.read().decode("utf-8", "replace")
        except OSError:
            continue
        matches = SESSION_RE.findall(text)
        if matches:
            return matches[-1]
    return ""


def read_accounts(folder: Path) -> list[Account]:
    folder = Path(folder)
    config_dir = folder / "config"
    if not config_dir.is_dir():
        return []
    accounts: list[Account] = []
    try:
        paths = sorted(config_dir.glob("onebot_*.json"))
    except OSError:
        return []
    for path in paths:
        match = ACCOUNT_FILE_RE.match(path.name)
        if match is None:
            continue
        uin = match.group(1)
        data = _read_json(path)
        if not data:
            # 读不出来或内容为空的配置不要碰，避免覆盖用户文件。
            continue
        networks = data.get("networks")
        if not isinstance(networks, dict):
            networks = {}
        raw_servers = networks.get("httpServers")
        servers: list[HttpServer] = []
        if isinstance(raw_servers, list):
            for index, entry in enumerate(raw_servers):
                if not isinstance(entry, dict):
                    continue
                if entry.get("enabled") is False:
                    continue
                port = _as_int(entry.get("port"))
                if not 0 < port < 65536:
                    continue
                servers.append(
                    HttpServer(
                        host=str(entry.get("host") or "127.0.0.1").strip(),
                        port=port,
                        path=_normalize_path(entry.get("path")),
                        token=str(entry.get("accessToken") or "").strip(),
                        index=index,
                    )
                )
        raw_clients = networks.get("httpClients")
        clients = (
            [dict(item) for item in raw_clients if isinstance(item, dict)]
            if isinstance(raw_clients, list)
            else []
        )
        reserved: set[int] = set()
        for key in ("httpServers", "wsServers"):
            entries = networks.get(key)
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                port = _as_int(entry.get("port"))
                if 0 < port < 65536:
                    reserved.add(port)
        accounts.append(
            Account(
                uin=uin,
                config_path=path,
                servers=servers,
                http_clients=clients,
                last_active=_last_active(folder, uin, path),
                reserved_ports=reserved,
            )
        )
    accounts.sort(key=lambda account: account.last_active, reverse=True)
    return accounts


def probe_account(account: Account, timeout: float = 1.2) -> Account:
    """按端口逐个试 OneBot 认证；成功即说明这个账号正在运行。"""
    errors: list[str] = []
    for server in account.servers:
        if not port_open(server.connect_host, server.port, DEFAULT_TCP_TIMEOUT):
            continue
        try:
            info = OneBotClient(
                server.base_url, server.token, timeout=max(1.0, float(timeout))
            ).get_login_info()
        except Exception as exc:
            errors.append(" ".join(str(exc).split())[:MAX_ERROR_CHARS])
            continue
        account.live = True
        account.server = server
        account.nickname = str(info.get("nickname") or "").strip()
        logged_uin = str(info.get("user_id") or "").strip()
        if logged_uin and logged_uin != account.uin:
            account.error = f"登录账号 {logged_uin} 与配置文件名不一致"
        return account
    account.error = errors[0] if errors else "端口没有监听"
    return account


def detect_account(
    folder: Path, probe: bool = True, timeout: float = 1.2
) -> Detection:
    folder = Path(folder)
    accounts = read_accounts(folder)
    if probe:
        for account in accounts:
            probe_account(account, timeout)
    live = [account for account in accounts if account.live]
    last_uin = latest_session_uin(folder)

    def rank(account: Account) -> tuple[int, float]:
        return (1 if account.uin == last_uin else 0, account.last_active)

    if live:
        account = max(live, key=rank)
        return Detection(
            folder, account, accounts, True, f"已连接 SnowLuma：{account.describe()}"
        )
    if accounts:
        account = max(accounts, key=rank)
        account.server = account.server or (
            account.servers[0] if account.servers else None
        )
        return Detection(
            folder,
            account,
            accounts,
            False,
            f"SnowLuma 当前没有运行，按最近使用的账号 {account.uin} 配置",
        )
    return Detection(folder, None, accounts, False, "没有找到 config/onebot_*.json")


def _unique_name(networks: dict[str, Any], base: str) -> str:
    used: set[str] = set()
    for key in ("httpServers", "httpClients", "wsServers", "wsClients"):
        items = networks.get(key)
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, dict) and item.get("name"):
                used.add(str(item["name"]).casefold())
    candidate = base
    index = 2
    while candidate.casefold() in used:
        candidate = f"{base}-{index}"
        index += 1
    return candidate


def merge_http_server(
    config: dict[str, Any],
    preferred_port: int = 3000,
    avoid_ports: set[int] | None = None,
) -> tuple[HttpServer | None, list[dict[str, Any]], bool, bool]:
    """确保账号有一个可用的 HTTP 服务。

    返回 ``(server, servers, changed, created)``。没有空闲端口时 server 为 None。
    """
    networks = config.setdefault("networks", {})
    if not isinstance(networks, dict):
        networks = {}
        config["networks"] = networks
    raw_servers = networks.get("httpServers")
    if not isinstance(raw_servers, list):
        raw_servers = []
        networks["httpServers"] = raw_servers
    servers: list[dict[str, Any]] = raw_servers

    for index, entry in enumerate(servers):
        if not isinstance(entry, dict):
            continue
        if entry.get("enabled") is False:
            continue
        port = _as_int(entry.get("port"))
        if not 0 < port < 65536:
            continue
        return (
            HttpServer(
                host=str(entry.get("host") or "127.0.0.1").strip(),
                port=port,
                path=_normalize_path(entry.get("path")),
                token=str(entry.get("accessToken") or "").strip(),
                index=index,
            ),
            servers,
            False,
            False,
        )

    for index, entry in enumerate(servers):
        if not isinstance(entry, dict):
            continue
        port = _as_int(entry.get("port"))
        if not 0 < port < 65536:
            continue
        if entry.get("enabled") is False:
            entry["enabled"] = True
            return (
                HttpServer(
                    host=str(entry.get("host") or "127.0.0.1").strip(),
                    port=port,
                    path=_normalize_path(entry.get("path")),
                    token=str(entry.get("accessToken") or "").strip(),
                    index=index,
                ),
                servers,
                True,
                False,
            )

    port = pick_free_port(preferred_port, set(avoid_ports or ()))
    if not port:
        return None, servers, False, False
    import secrets

    entry = {
        "name": _unique_name(networks, "http-default"),
        "enabled": True,
        "host": "127.0.0.1",
        "port": port,
        "path": "/",
        "enableWebSocket": False,
        "enableSse": False,
        "accessToken": secrets.token_urlsafe(48),
        "messageFormat": "array",
        "reportSelfMessage": False,
    }
    servers.append(entry)
    server = HttpServer(
        host="127.0.0.1",
        port=port,
        path="/",
        token=str(entry["accessToken"]),
        index=len(servers) - 1,
    )
    return server, servers, True, True


def _normalize_url(value: Any) -> str:
    return str(value or "").strip().rstrip("/")


def merge_http_client(
    config: dict[str, Any], url: str, token: str
) -> tuple[bool, str]:
    """把事件上报地址合并进 httpClients，保留其他上报项。

    返回 ``(changed, client_token)``。
    """
    networks = config.setdefault("networks", {})
    if not isinstance(networks, dict):
        networks = {}
        config["networks"] = networks
    raw_clients = networks.get("httpClients")
    if not isinstance(raw_clients, list):
        raw_clients = []
        networks["httpClients"] = raw_clients
    clients: list[dict[str, Any]] = raw_clients
    servers = _server_endpoints(networks)
    target = _normalize_url(url)
    client_token = str(token or "").strip()
    before = json.dumps(clients, ensure_ascii=False, sort_keys=True)

    # 清掉两类无效上报项：指向 SnowLuma 自己 HTTP 服务的回环，
    # 以及以前端口写错时留下的 qq-bridge* 旧条目。
    pruned: list[dict[str, Any]] = []
    for item in clients:
        if not isinstance(item, dict):
            continue
        item_url = _normalize_url(item.get("url"))
        name = str(item.get("name") or "").strip().casefold()
        if item_url and _matches_endpoint(item_url, servers):
            continue
        if item_url != target and (
            name == DEFAULT_CLIENT_NAME.casefold()
            or name.startswith(DEFAULT_CLIENT_NAME.casefold() + "-")
        ):
            continue
        pruned.append(item)
    clients[:] = pruned

    existing: dict[str, Any] | None = None
    for item in clients:
        if not isinstance(item, dict):
            continue
        if _normalize_url(item.get("url")) == target:
            existing = item
            break

    if existing is None:
        existing = {
            "name": _unique_name(networks, DEFAULT_CLIENT_NAME),
            "enabled": True,
            "url": str(url).strip(),
            "accessToken": client_token,
            "messageFormat": "array",
            "reportSelfMessage": False,
            "timeoutMs": 5000,
        }
        clients.append(existing)
    else:
        existing["enabled"] = True
        existing["url"] = str(url).strip()
        existing["accessToken"] = client_token
        existing["messageFormat"] = "array"
        existing["reportSelfMessage"] = False
        if "timeoutMs" not in existing:
            existing["timeoutMs"] = 5000

    # 同一个地址只保留第一条，避免 SnowLuma 重复推送。
    seen = False
    deduped: list[dict[str, Any]] = []
    for item in clients:
        if not isinstance(item, dict):
            continue
        if _normalize_url(item.get("url")) == target:
            if seen:
                continue
            seen = True
        deduped.append(item)
    clients[:] = deduped

    after = json.dumps(clients, ensure_ascii=False, sort_keys=True)
    return before != after, client_token


def _backup_config(path: Path) -> Path | None:
    name = f"{path.name}.bak-qqbridge-{time.strftime('%Y%m%d-%H%M%S')}"
    backup = path.with_name(name)
    try:
        backup.write_bytes(path.read_bytes())
    except OSError:
        return None
    return backup


def configure_account(
    account: Account,
    url: str,
    token: str,
    preferred_port: int = 3000,
    avoid_ports: set[int] | None = None,
) -> ConfigureResult:
    """写入账号的 httpServers/httpClients，并返回最终使用的服务。"""
    path = Path(account.config_path)
    config = _read_json(path)
    if not config:
        return ConfigureResult(None, False, False, "", message="读取 SnowLuma 账号配置失败。")
    networks = config.get("networks")
    if isinstance(networks, dict) and _matches_endpoint(
        url, _server_endpoints(networks)
    ):
        return ConfigureResult(
            None,
            False,
            False,
            "",
            message="事件上报地址不能指向 SnowLuma 自己的 HTTP 服务。",
        )

    server, servers, server_changed, created = merge_http_server(
        config, preferred_port, avoid_ports
    )
    if server is None:
        return ConfigureResult(
            None, False, False, "", message="没有可用的本机端口，无法启用 SnowLuma HTTP 服务。"
        )

    client_changed, client_token = merge_http_client(config, url, token or server.token)
    changed = server_changed or client_changed
    backup: Path | None = None
    if changed:
        backup = _backup_config(path)
        try:
            _write_json_atomic(path, config)
        except OSError as exc:
            return ConfigureResult(
                None,
                False,
                created,
                client_token,
                backup,
                f"写入 SnowLuma 账号配置失败：{exc}",
            )

    account.servers = [
        HttpServer(
            host=str(entry.get("host") or "127.0.0.1").strip(),
            port=_as_int(entry.get("port")),
            path=_normalize_path(entry.get("path")),
            token=str(entry.get("accessToken") or "").strip(),
            index=index,
        )
        for index, entry in enumerate(servers)
        if isinstance(entry, dict)
        and _as_int(entry.get("port")) > 0
        and entry.get("enabled") is not False
    ]
    account.server = server
    account.http_clients = [
        dict(item) for item in config.get("networks", {}).get("httpClients", [])
        if isinstance(item, dict)
    ]
    return ConfigureResult(server, changed, created, client_token, backup)
