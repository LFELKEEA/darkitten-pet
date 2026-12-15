from __future__ import annotations

"""SnowLuma WebUI API 的最小客户端。

认证方式（来自 2.2.x - 2.4.x 的 WebUI 实现）：
- POST /api/login  {"password": "..."} → {"success": true, "token": "..."}
- 之后请求带 x-snowluma-token 或 Authorization: Bearer <token>

本插件只用只读接口：账号列表、运行状态。不修改任何配置。
"""

import json
import urllib.error
import urllib.request


class WebUIError(Exception):
    """WebUI 请求失败。"""


class WebUIClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 5099, timeout: float = 8.0) -> None:
        self.base = f"http://{host}:{int(port)}"
        self.timeout = timeout
        self.token = ""

    # ---------- 底层 ----------

    def _request(self, path: str, payload: dict | None = None) -> dict:
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if self.token:
            headers["x-snowluma-token"] = self.token
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            message = ""
            try:
                body = json.loads(raw.decode("utf-8", errors="replace"))
                message = str(body.get("message") or "")
            except ValueError:
                pass
            if exc.code == 401:
                raise WebUIError(message or "密码错误或登录已失效") from exc
            if exc.code == 429:
                raise WebUIError(message or "登录尝试过多，请稍后再试") from exc
            raise WebUIError(message or f"HTTP {exc.code}") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise WebUIError(f"连不上 WebUI（{self.base}）：{exc}") from exc
        if not raw:
            return {}
        try:
            body = json.loads(raw.decode("utf-8", errors="replace"))
        except ValueError as exc:
            raise WebUIError("WebUI 返回了无法解析的内容") from exc
        return body if isinstance(body, dict) else {}

    # ---------- 接口 ----------

    def probe(self) -> bool:
        """不登录探测 WebUI 是否在线。"""
        self._request("/api/auth/state")
        return True

    def login(self, password: str) -> str:
        body = self._request("/api/login", {"password": str(password or "")})
        if body.get("needsTotp"):
            raise WebUIError("这个实例开启了二次验证，请先在网页里登录")
        if not body.get("success"):
            raise WebUIError(str(body.get("message") or "密码错误"))
        token = str(body.get("token") or "")
        if not token:
            raise WebUIError("登录成功但没有拿到令牌")
        self.token = token
        return token

    def qq_list(self) -> list[dict]:
        body = self._request("/api/qq-list")
        items = body.get("list")
        return [item for item in items or [] if isinstance(item, dict)]

    def status(self) -> dict:
        return self._request("/api/status")

    def connections(self) -> list[dict]:
        body = self._request("/api/connections")
        items = body.get("list")
        return [item for item in items or [] if isinstance(item, dict)]


def fetch_accounts(
    host: str,
    port: int,
    password: str,
    timeout: float = 8.0,
) -> tuple[list[dict], str]:
    """登录并取账号列表，返回 (账号列表, 错误信息)。"""
    client = WebUIClient(host, port, timeout=timeout)
    try:
        client.login(password)
        return client.qq_list(), ""
    except WebUIError as exc:
        return [], str(exc)
