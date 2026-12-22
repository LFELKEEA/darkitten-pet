from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "lfelkeea.qq_bridge"
sys.path.insert(0, str(PLUGIN))

from lfelkeea_qq_bridge import snowluma_accounts as accounts  # noqa: E402
from lfelkeea_qq_bridge import service as service_module  # noqa: E402
from lfelkeea_qq_bridge.service import normalize_settings  # noqa: E402
from lfelkeea_qq_bridge.snowluma_accounts import (  # noqa: E402
    Account,
    ConfigureResult,
    Detection,
    HttpServer,
    configure_account,
    detect_account,
    latest_session_uin,
    merge_http_client,
    merge_http_server,
    read_accounts,
)


def write_account(
    folder: Path,
    uin: str,
    *,
    port: int = 3000,
    token: str = "server-token",
    clients: list[dict] | None = None,
    servers: list[dict] | None = None,
) -> Path:
    config_dir = folder / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "mode": "snapshot",
        "networks": {
            "httpServers": servers
            if servers is not None
            else [
                {
                    "name": "http-default",
                    "enabled": True,
                    "host": "127.0.0.1",
                    "port": port,
                    "path": "/",
                    "accessToken": token,
                    "messageFormat": "array",
                    "reportSelfMessage": False,
                }
            ],
            "httpClients": clients or [],
        },
    }
    path = config_dir / f"onebot_{uin}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class ReadAccountsTests(unittest.TestCase):
    def test_reads_enabled_servers_and_clients(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_account(
                folder,
                "10001",
                clients=[{"name": "old", "url": "http://127.0.0.1:1/x"}],
            )
            write_account(
                folder,
                "10002",
                servers=[
                    {"port": 3001, "enabled": False},
                    {"port": 3002, "path": "api", "accessToken": " t "},
                ],
            )
            found = {account.uin: account for account in read_accounts(folder)}
        self.assertEqual(set(found), {"10001", "10002"})
        self.assertEqual(found["10001"].servers[0].port, 3000)
        self.assertEqual(found["10001"].http_clients[0]["name"], "old")
        self.assertEqual(len(found["10002"].servers), 1)
        self.assertEqual(found["10002"].servers[0].path, "/api")
        self.assertEqual(found["10002"].servers[0].token, "t")

    def test_reserves_http_and_ws_ports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = write_account(folder, "10001", port=3000)
            data = json.loads(path.read_text(encoding="utf-8"))
            data["networks"]["wsServers"] = [
                {"name": "ws-default", "enabled": True, "host": "127.0.0.1", "port": 3001}
            ]
            path.write_text(json.dumps(data), encoding="utf-8")
            account = read_accounts(folder)[0]
        self.assertEqual(account.reserved_ports, {3000, 3001})

    def test_ignores_other_files_and_bad_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            config_dir = folder / "config"
            config_dir.mkdir()
            (config_dir / "onebot_abc.json").write_text("{}", encoding="utf-8")
            (config_dir / "onebot_123.json").write_text("not json", encoding="utf-8")
            self.assertEqual(read_accounts(folder), [])

    def test_latest_session_uin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            logs = folder / "logs"
            logs.mkdir()
            first = logs / "snowluma-1.log"
            first.write_text("boot\nsession started: UIN=111\n", encoding="utf-8")
            self.assertEqual(latest_session_uin(folder), "111")
            second = logs / "snowluma-2.log"
            second.write_text("reconnect\nsession started: UIN=222\n", encoding="utf-8")
            # 明确拉开修改时间，避免同一秒内排序不稳定。
            import os
            import time

            now = time.time()
            os.utime(first, (now - 10, now - 10))
            os.utime(second, (now, now))
            self.assertEqual(latest_session_uin(folder), "222")


class DetectAccountTests(unittest.TestCase):
    def test_prefers_live_account(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_account(folder, "111", port=3000)
            write_account(folder, "222", port=3003)

            def fake_client(base_url: str, token: str, timeout: float = 1.2):
                if ":3003" in base_url:
                    info = {"nickname": "大肥鱼", "user_id": 222}
                else:
                    raise RuntimeError("unauthorized")
                return SimpleNamespace(get_login_info=lambda: info)

            with mock.patch.object(
                accounts, "port_open", return_value=True
            ), mock.patch.object(accounts, "OneBotClient", fake_client):
                detection = detect_account(folder)
        self.assertTrue(detection.live)
        self.assertIsNotNone(detection.account)
        self.assertEqual(detection.account.uin, "222")
        self.assertEqual(detection.account.nickname, "大肥鱼")
        self.assertEqual(detection.account.server.port, 3003)

    def test_offline_prefers_latest_session_over_newer_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            old = write_account(folder, "111")
            write_account(folder, "222")
            logs = folder / "logs"
            logs.mkdir()
            (logs / "snowluma-1.log").write_text(
                "session started: UIN=111\n", encoding="utf-8"
            )
            # 让 222 的配置更新，模拟最近编辑过但实际登录的是 111。
            import os
            import time

            past = time.time() - 100
            os.utime(old, (past, past))
            with mock.patch.object(accounts, "port_open", return_value=False):
                detection = detect_account(folder)
        self.assertFalse(detection.live)
        self.assertEqual(detection.account.uin, "111")

    def test_no_accounts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            detection = detect_account(Path(tmp), probe=False)
        self.assertIsNone(detection.account)
        self.assertEqual(detection.accounts, [])


class MergeTests(unittest.TestCase):
    def test_creates_http_server_with_token(self) -> None:
        config = {"networks": {"httpServers": [], "httpClients": []}}
        with mock.patch.object(accounts, "pick_free_port", return_value=3011):
            server, servers, changed, created = merge_http_server(config)
        self.assertTrue(changed)
        self.assertTrue(created)
        self.assertEqual(server.port, 3011)
        self.assertTrue(server.token)
        self.assertEqual(servers[0]["messageFormat"], "array")
        self.assertFalse(servers[0]["reportSelfMessage"])

    def test_reenables_disabled_server(self) -> None:
        config = {
            "networks": {
                "httpServers": [
                    {"port": 3005, "enabled": False, "accessToken": "old"}
                ]
            }
        }
        server, servers, changed, created = merge_http_server(config)
        self.assertTrue(changed)
        self.assertFalse(created)
        self.assertEqual(server.port, 3005)
        self.assertTrue(servers[0]["enabled"])

    def test_merge_client_updates_and_dedupes(self) -> None:
        config = {
            "networks": {
                "httpClients": [
                    {"name": "keep", "url": "http://127.0.0.1:9000/x"},
                    {"name": "mine", "url": "http://127.0.0.1:8766/onebot/"},
                    {"name": "dup", "url": "http://127.0.0.1:8766/onebot"},
                ]
            }
        }
        changed, token = merge_http_client(
            config, "http://127.0.0.1:8766/onebot", "secret"
        )
        clients = config["networks"]["httpClients"]
        self.assertTrue(changed)
        self.assertEqual(token, "secret")
        self.assertEqual([item["name"] for item in clients], ["keep", "mine"])
        self.assertEqual(clients[1]["accessToken"], "secret")
        self.assertEqual(clients[1]["messageFormat"], "array")
        self.assertFalse(clients[1]["reportSelfMessage"])
        self.assertIn("timeoutMs", clients[1])

    def test_merge_client_removes_self_loop_and_stale_bridge_entries(self) -> None:
        config = {
            "networks": {
                "httpServers": [
                    {"name": "http-default", "host": "127.0.0.1", "port": 3000}
                ],
                "httpClients": [
                    {
                        "name": "qq-bridge",
                        "url": "http://127.0.0.1:8766/onebot",
                        "accessToken": "old",
                    },
                    {
                        "name": "qq-bridge-2",
                        "url": "http://127.0.0.1:3000/onebot",
                        "accessToken": "loop",
                    },
                    {"name": "keep", "url": "http://127.0.0.1:9000/x"},
                ],
            }
        }
        changed, token = merge_http_client(
            config, "http://127.0.0.1:8766/onebot", "new"
        )
        clients = config["networks"]["httpClients"]
        self.assertTrue(changed)
        self.assertEqual(token, "new")
        self.assertEqual([item["name"] for item in clients], ["qq-bridge", "keep"])
        self.assertEqual(clients[0]["accessToken"], "new")

    def test_configure_account_rejects_self_url(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_account(folder, "777", port=3000)
            account = read_accounts(folder)[0]
            result = configure_account(
                account, "http://127.0.0.1:3000/onebot", "token"
            )
            self.assertIsNone(result.server)
            self.assertIn("不能指向 SnowLuma 自己", result.message)

    def test_configure_account_writes_backup_and_reuses_server_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = write_account(folder, "777", token="server-token")
            account = read_accounts(folder)[0]
            result = configure_account(
                account, "http://127.0.0.1:8766/onebot", ""
            )
            self.assertTrue(result.changed)
            self.assertIsNotNone(result.backup)
            self.assertTrue(Path(result.backup).exists())
            data = json.loads(path.read_text(encoding="utf-8"))
            client = data["networks"]["httpClients"][0]
            self.assertEqual(client["accessToken"], "server-token")
            self.assertEqual(client["url"], "http://127.0.0.1:8766/onebot")
            self.assertEqual(client["name"], "qq-bridge")
            self.assertFalse(client["reportSelfMessage"])

            again = configure_account(account, "http://127.0.0.1:8766/onebot", "")
            self.assertFalse(again.changed)
            self.assertIsNone(again.backup)


class FakeManager:
    def __init__(self, *args, **kwargs) -> None:
        self.configures: list[dict] = []
        self.starts = 0
        self.stops = 0
        self.restarts = 0
        self.restart_result = True
        self.managed = False

    def configure(self, settings: dict, http: str | None = None) -> None:
        self.configures.append(dict(settings))

    def start_async(self, force: bool = False) -> None:
        self.starts += 1

    def stop(self) -> None:
        self.stops += 1

    def status(self) -> dict:
        return {
            "managed": self.managed,
            "pid": 1 if self.managed else 0,
            "alive": self.managed,
            "external": not self.managed,
        }

    def restart_owned(self) -> bool:
        self.restarts += 1
        return self.restart_result


class FakeAPI:
    version = 1

    def __init__(self) -> None:
        self.settings: dict = {}
        self.saved: list[dict] = []
        self.info = SimpleNamespace(folder=PLUGIN)
        self.manager = SimpleNamespace(state_dir=Path(tempfile.mkdtemp()))

    def say(self, message: str, duration: int = 5000) -> None:
        pass

    def log(self, message: str) -> None:
        pass

    def save_settings(self, values: dict) -> None:
        self.saved.append(dict(values))
        self.settings.update(values)

    def every(self, interval_ms: int, callback) -> None:
        pass


def make_service(api: FakeAPI | None = None, manager: FakeManager | None = None):
    api = api or FakeAPI()
    manager = manager or FakeManager()
    with mock.patch.object(service_module, "SnowLumaManager", return_value=manager):
        service = service_module.QQBridgeService(api)
    return service, manager, api


def account_with_server(uin: str = "123456") -> Account:
    server = HttpServer("127.0.0.1", 3000, "/", "token")
    return Account(
        uin=uin,
        config_path=Path("onebot_123456.json"),
        servers=[server],
        server=server,
        live=True,
        nickname="大肥鱼",
        reserved_ports={3000},
    )


class ServicePlanTests(unittest.TestCase):
    def test_choose_event_port(self) -> None:
        service, _, _ = make_service()
        with mock.patch.object(service_module, "port_is_free", return_value=True):
            self.assertEqual(service._choose_event_port(8766, "127.0.0.1", 0), 8766)
        with mock.patch.object(service_module, "port_is_free", return_value=False):
            # 当前实例已经监听别的端口时保留它，避免每次保存都改端口。
            self.assertEqual(service._choose_event_port(8766, "127.0.0.1", 9000), 9000)
        with mock.patch.object(
            service_module, "port_is_free", side_effect=[False, False, True]
        ):
            self.assertEqual(service._choose_event_port(8766, "127.0.0.1", 0), 8767)
        with mock.patch.object(service_module, "port_is_free", return_value=False):
            self.assertEqual(service._choose_event_port(8766, "127.0.0.1", 0), 0)

    def test_choose_event_port_avoids_snowluma_ports(self) -> None:
        service, _, _ = make_service()
        avoid = {3000, 3001, 5099}
        with mock.patch.object(service_module, "port_is_free", return_value=True):
            # 3000 是 SnowLuma 自己的 HTTP 端口，即使空闲也不能用。
            self.assertEqual(
                service._choose_event_port(3000, "127.0.0.1", 0, avoid), 8766
            )
            self.assertEqual(
                service._choose_event_port(8766, "127.0.0.1", 3000, avoid), 8766
            )

    def test_plan_writes_account_settings(self) -> None:
        service, _, _ = make_service()
        account = account_with_server()
        base = normalize_settings(
            {"http_port": 8766, "event_secret": "", "snowluma_dir": "D:/SnowLuma"}
        )
        configured = ConfigureResult(
            account.server, True, False, "client-token", Path("backup.json")
        )
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            service_module, "detect_snowluma_dir", return_value=Path(tmp)
        ), mock.patch.object(
            service_module,
            "detect_account",
            return_value=Detection(
                Path(tmp), account, [account], True, "ok"
            ),
        ), mock.patch.object(
            service_module, "port_is_free", return_value=True
        ), mock.patch.object(
            service_module, "port_open", return_value=False
        ), mock.patch.object(
            service_module,
            "webui_endpoint",
            return_value=("127.0.0.1", 5099),
        ), mock.patch.object(
            service_module, "configure_account", return_value=configured
        ) as writer:
            plan = service._plan_snowluma_config(base, probe=True)
        self.assertTrue(plan["ok"])
        self.assertEqual(plan["updates"]["snowluma_http"], "http://127.0.0.1:3000")
        self.assertEqual(plan["updates"]["access_token"], "token")
        self.assertEqual(plan["updates"]["event_secret"], "client-token")
        self.assertEqual(plan["updates"]["http_port"], 8766)
        writer.assert_called_once()
        self.assertEqual(
            writer.call_args.args[1], "http://127.0.0.1:8766/onebot"
        )

    def test_plan_probe_false_still_detects_running_instance(self) -> None:
        service, _, _ = make_service()
        account = account_with_server()
        account.live = False
        base = normalize_settings({"http_port": 8766, "snowluma_dir": "D:/SnowLuma"})
        configured = ConfigureResult(
            account.server, True, False, "client-token", Path("backup.json")
        )
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            service_module, "detect_snowluma_dir", return_value=Path(tmp)
        ), mock.patch.object(
            service_module,
            "detect_account",
            return_value=Detection(Path(tmp), account, [account], False, "offline"),
        ), mock.patch.object(
            service_module, "port_is_free", return_value=True
        ), mock.patch.object(
            service_module, "port_open", return_value=True
        ), mock.patch.object(
            service_module,
            "webui_endpoint",
            return_value=("127.0.0.1", 5099),
        ), mock.patch.object(
            service_module, "configure_account", return_value=configured
        ):
            plan = service._plan_snowluma_config(base, probe=False)
        self.assertTrue(plan["ok"])
        self.assertTrue(plan["live"])
        self.assertIn("重启 SnowLuma", plan["message"])

    def test_plan_moves_port_off_snowluma_server_port(self) -> None:
        service, _, _ = make_service()
        account = account_with_server()
        base = normalize_settings({"http_port": 3000, "snowluma_dir": "D:/SnowLuma"})
        configured = ConfigureResult(
            account.server, False, False, "client-token", None
        )
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            service_module, "detect_snowluma_dir", return_value=Path(tmp)
        ), mock.patch.object(
            service_module,
            "detect_account",
            return_value=Detection(Path(tmp), account, [account], True, "ok"),
        ), mock.patch.object(
            service_module, "port_is_free", return_value=True
        ), mock.patch.object(
            service_module, "port_open", return_value=False
        ), mock.patch.object(
            service_module,
            "webui_endpoint",
            return_value=("127.0.0.1", 5099),
        ), mock.patch.object(
            service_module, "configure_account", return_value=configured
        ) as writer:
            plan = service._plan_snowluma_config(base, probe=True)
        self.assertTrue(plan["ok"])
        self.assertEqual(plan["updates"]["http_port"], 8766)
        self.assertIn("SnowLuma 自己使用的端口", plan["message"])
        self.assertEqual(
            writer.call_args.args[1], "http://127.0.0.1:8766/onebot"
        )
        self.assertIn(3000, writer.call_args.kwargs["avoid_ports"])
        self.assertIn(5099, writer.call_args.kwargs["avoid_ports"])
        self.assertIn(8766, writer.call_args.kwargs["avoid_ports"])

    def test_plan_reports_http_down_and_needs_restart(self) -> None:
        service, _, _ = make_service()
        account = account_with_server()
        account.live = False
        base = normalize_settings({"http_port": 8766, "snowluma_dir": "D:/SnowLuma"})
        configured = ConfigureResult(
            account.server, False, False, "client-token", None
        )

        def fake_port_open(host: str, port: int, timeout: float = 0.4) -> bool:
            return int(port) == 5099

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            service_module, "detect_snowluma_dir", return_value=Path(tmp)
        ), mock.patch.object(
            service_module,
            "detect_account",
            return_value=Detection(Path(tmp), account, [account], False, "offline"),
        ), mock.patch.object(
            service_module, "port_is_free", return_value=True
        ), mock.patch.object(
            service_module, "port_open", side_effect=fake_port_open
        ), mock.patch.object(
            service_module,
            "webui_endpoint",
            return_value=("127.0.0.1", 5099),
        ), mock.patch.object(
            service_module, "configure_account", return_value=configured
        ):
            plan = service._plan_snowluma_config(base, probe=True)
        self.assertTrue(plan["ok"])
        self.assertTrue(plan["needs_restart"])
        self.assertFalse(plan["live"])
        self.assertIn("接管并重启", plan["message"])

    def test_plan_without_snowluma(self) -> None:
        service, _, _ = make_service()
        with mock.patch.object(
            service_module, "detect_snowluma_dir", return_value=None
        ):
            plan = service._plan_snowluma_config(normalize_settings({}), probe=True)
        self.assertFalse(plan["ok"])
        self.assertIn("SnowLuma", plan["message"])

    def test_finish_restarts_owned_instance(self) -> None:
        service, manager, _ = make_service()
        manager.managed = True
        service.apply_settings = mock.Mock(return_value={"ok": True, "message": ""})
        plan = {
            "ok": True,
            "message": "done",
            "updates": {},
            "account": account_with_server(),
            "live": True,
            "changed": True,
        }
        calls: list[tuple] = []
        service._finish_auto_config(plan, lambda *args: calls.append(args))
        self.assertEqual(manager.restarts, 1)
        self.assertEqual(calls, [(True, "done 已自动重启由插件启动的 SnowLuma。", False)])

    def test_finish_asks_for_external_restart(self) -> None:
        service, manager, _ = make_service()
        manager.managed = False
        service.apply_settings = mock.Mock(return_value={"ok": True, "message": ""})
        plan = {
            "ok": True,
            "message": "done",
            "updates": {},
            "account": account_with_server(),
            "live": True,
            "changed": True,
        }
        calls: list[tuple] = []
        service._finish_auto_config(plan, lambda *args: calls.append(args))
        self.assertEqual(manager.restarts, 0)
        self.assertEqual(calls, [(True, "done", True)])

    def test_finish_restarts_when_http_is_blocked(self) -> None:
        service, manager, _ = make_service()
        manager.managed = False
        service.apply_settings = mock.Mock(return_value={"ok": True, "message": ""})
        plan = {
            "ok": True,
            "message": "http down",
            "updates": {},
            "account": account_with_server(),
            "live": False,
            "changed": False,
            "needs_restart": True,
        }
        calls: list[tuple] = []
        service._finish_auto_config(plan, lambda *args: calls.append(args))
        self.assertEqual(manager.restarts, 0)
        self.assertEqual(calls, [(True, "http down", True)])
        self.assertTrue(service._snowluma_http_blocked)

        manager.managed = True
        calls.clear()
        service._finish_auto_config(plan, lambda *args: calls.append(args))
        self.assertEqual(manager.restarts, 1)
        self.assertEqual(calls, [(True, "http down 已自动重启由插件启动的 SnowLuma。", False)])
        self.assertFalse(service._snowluma_http_blocked)

    def test_start_keeps_local_backup(self) -> None:
        api = FakeAPI()
        state = Path(tempfile.mkdtemp())
        api.manager = SimpleNamespace(state_dir=state)
        state_dir = state / service_module.PLUGIN_ID
        state_dir.mkdir(parents=True)
        (state_dir / "settings.json").write_text(
            json.dumps(
                {
                    "auto_start_snowluma": False,
                    "auto_config_snowluma": True,
                    "snowluma_dir": "D:/SnowLuma",
                }
            ),
            encoding="utf-8",
        )
        api.settings.update(
            {
                "auto_start_snowluma": True,
                "snowluma_dir": "",
                "snowluma_http": "http://127.0.0.1:3000",
            }
        )
        service, manager, _ = make_service(api)
        service._auto_configure_startup = mock.Mock()
        service.check_async = mock.Mock()

        class FakeServer:
            def __init__(self, *args, **kwargs) -> None:
                self.bound_port = 8766

            def start(self) -> int:
                return self.bound_port

            def stop(self) -> None:
                pass

        with mock.patch.object(service_module, "EventServer", FakeServer):
            service.start()
        self.assertFalse(service.settings["auto_start_snowluma"])
        self.assertEqual(service.settings["snowluma_dir"], "D:/SnowLuma")
        service.stop()


if __name__ == "__main__":
    unittest.main()
