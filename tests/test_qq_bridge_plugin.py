from __future__ import annotations

import hashlib
import hmac
import json
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "lfelkeea.qq_bridge"
sys.path.insert(0, str(PLUGIN))

from lfelkeea_qq_bridge import analysis, commands, onebot, store, text  # noqa: E402
from lfelkeea_qq_bridge.service import (  # noqa: E402
    QQBridgeService,
    _format_qzone,
    _parse_allow_target,
    _parse_custom_faces,
    normalize_settings,
)


class FakeAPI:
    version = 1

    def __init__(self, settings: dict | None = None, state_dir: Path | None = None) -> None:
        self.settings = dict(settings or {})
        self.said: list[str] = []
        self.logs: list[str] = []
        self.saved: list[dict] = []
        self.timers: list[tuple[int, object]] = []
        self.chat_calls: list[list[dict]] = []
        self.reply = "好的。"
        self.chat_error: str | None = None
        self.info = SimpleNamespace(folder=PLUGIN)
        self.manager = SimpleNamespace(state_dir=state_dir or Path(tempfile.mkdtemp()))

    def say(self, message: str, duration: int = 5000) -> None:
        self.said.append(message)

    def log(self, message: str) -> None:
        self.logs.append(message)

    def save_settings(self, values: dict) -> None:
        self.saved.append(dict(values))
        self.settings.update(values)

    def every(self, interval_ms: int, callback) -> None:
        self.timers.append((interval_ms, callback))

    def chat(self, messages, callback) -> None:
        self.chat_calls.append(messages)
        callback(self.reply, self.chat_error)


class FakeClient:
    def __init__(self) -> None:
        self.sent: list[tuple[str, list[dict]]] = []
        self.qzone: list[dict] = []
        self.qzone_posts: list[dict] = [{"tid": "t1", "content": "今天的猫", "comment_num": 0}]
        self.qzone_details: dict[str, list[dict]] = {}
        self.qzone_comments: list[dict] = []
        self.custom_faces: list[dict] = [
            {"emoji_id": "face-a", "desc": "猫猫", "url": "http://x/a.png"}
        ]
        self.custom_face_sent: list[dict] = []
        self.event = threading.Event()

    def send(self, conversation: str, segments: list[dict]) -> None:
        self.sent.append((conversation, segments))
        self.event.set()

    def get_login_info(self) -> dict:
        return {"user_id": 99999, "nickname": "小猫"}

    def publish_qzone(self, content: str, ugc_right: int = 4, images=None, target_uins=None) -> None:
        self.qzone.append(
            {
                "content": content,
                "ugc_right": ugc_right,
                "images": list(images or []),
                "target_uins": list(target_uins or []),
            }
        )
        self.event.set()

    def list_qzone(self, num: int = 20, target_uin: str = "") -> list[dict]:
        self.event.set()
        return list(self.qzone_posts)

    def qzone_detail(
        self, tid: str, target_uin: str = "", pos: int = 0, num: int = 50
    ) -> dict:
        self.event.set()
        return {"comments": list(self.qzone_details.get(tid, []))}

    def comment_qzone(
        self, tid: str, content: str, target_uin: str = "", images=None
    ) -> None:
        self.qzone_comments.append(
            {"tid": tid, "content": content, "target_uin": target_uin}
        )
        self.event.set()

    def delete_qzone(self, tid: str) -> None:
        self.qzone.append({"delete": tid})
        self.event.set()

    def fetch_custom_face_detail(self, count: int = 50) -> list[dict]:
        self.event.set()
        return list(self.custom_faces)

    def send_custom_face(
        self, emoji_id: str, group_id: str = "", user_id: str = ""
    ) -> None:
        self.custom_face_sent.append(
            {"emoji_id": emoji_id, "group_id": group_id, "user_id": user_id}
        )
        self.event.set()


def group_event(text_body: str = "在吗", *, message_id: int = 1) -> dict:
    return {
        "post_type": "message",
        "message_type": "group",
        "group_id": 123456,
        "user_id": 10001,
        "self_id": 99999,
        "message_id": message_id,
        "time": 1700000000,
        "sender": {"card": "小明"},
        "message": [
            {"type": "at", "data": {"qq": "99999"}},
            {"type": "text", "data": {"text": " " + text_body}},
        ],
    }


def private_event(text_body: str, *, user_id: int = 10001, message_id: int = 2) -> dict:
    return {
        "post_type": "message",
        "message_type": "private",
        "user_id": user_id,
        "self_id": 99999,
        "message_id": message_id,
        "time": 1700000000,
        "sender": {"nickname": "主人"},
        "message": [{"type": "text", "data": {"text": text_body}}],
    }


class TextTests(unittest.TestCase):
    def test_parse_array_message(self) -> None:
        message = text.parse_event(group_event("在吗"))
        assert message is not None
        self.assertTrue(message.is_group)
        self.assertTrue(message.at_self)
        self.assertEqual(message.conversation, "group:123456")
        self.assertEqual(message.sender_name, "小明")
        self.assertIn("在吗", message.text)

    def test_parse_cq_string(self) -> None:
        payload = {
            "post_type": "message",
            "message_type": "group",
            "group_id": 1,
            "user_id": 2,
            "self_id": 999,
            "message": "[CQ:at,qq=999] [CQ:face,id=14] 你好",
        }
        message = text.parse_event(payload)
        assert message is not None
        self.assertTrue(message.at_self)
        self.assertEqual(message.face_count, 1)
        self.assertIn("[face:14]", message.text)

    def test_ignore_sent_by_default(self) -> None:
        payload = group_event()
        payload["post_type"] = "message_sent"
        self.assertIsNone(text.parse_event(payload))
        self.assertIsNotNone(text.parse_event(payload, include_sent=True))

    def test_is_addressed(self) -> None:
        message = text.parse_event(group_event())
        assert message is not None
        self.assertTrue(text.is_addressed(message, "小猫"))
        plain = group_event("随便说说")
        plain["message"] = [{"type": "text", "data": {"text": "随便说说"}}]
        parsed = text.parse_event(plain)
        assert parsed is not None
        self.assertFalse(text.is_addressed(parsed, "小猫"))
        self.assertTrue(
            text.is_addressed(parsed, "小猫", group_trigger="all", reply_chance=1.0)
        )

    def test_sticker_and_custom_face_tags(self) -> None:
        cleaned, name = text.parse_sticker_tag("好喵[sticker:happy.png]")
        self.assertEqual(cleaned, "好喵")
        self.assertEqual(name, "happy.png")
        cleaned, name = text.parse_sticker_tag("好喵[表情包:开心]")
        self.assertEqual(cleaned, "好喵")
        self.assertEqual(name, "开心")
        cleaned, emoji_id = text.parse_custom_face_tag("好喵[mface:face-a]")
        self.assertEqual(cleaned, "好喵")
        self.assertEqual(emoji_id, "face-a")
        cleaned, emoji_id = text.parse_custom_face_tag("好喵[收藏表情:face-b]")
        self.assertEqual(cleaned, "好喵")
        self.assertEqual(emoji_id, "face-b")

    def test_sanitize_and_segments(self) -> None:
        self.assertEqual(text.sanitize_reply("[silent]"), "")
        cleaned = text.sanitize_reply("**你好**\n- 在的\n```py\nx\n```", 100)
        self.assertIn("你好", cleaned)
        self.assertNotIn("**", cleaned)
        self.assertNotIn("```", cleaned)
        segments = text.build_segments("你好", ["14"], ["C:/a.png"])
        self.assertEqual(segments[1], {"type": "face", "data": {"id": "14"}})
        self.assertEqual(segments[2]["type"], "image")

    def test_split_and_clean(self) -> None:
        self.assertEqual(text.split_text(""), [])
        chunks = text.split_text("a" * 500, 200)
        self.assertTrue(all(len(chunk) <= 200 for chunk in chunks))
        value = text.clean_incoming_text("@小猫 你好[face:14]", "小猫")
        self.assertEqual(value, "你好")


class StoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.store = store.JsonStore(self.tmp, PLUGIN / "persona.md")

    def test_persona_default_and_update(self) -> None:
        self.assertIn("小猫", self.store.persona())
        self.store.set_persona("新人格")
        self.assertEqual(self.store.persona(), "新人格")
        with self.assertRaises(ValueError):
            self.store.set_persona("")

    def test_memory_dedupe_and_remove(self) -> None:
        first = self.store.add_memory("主人喜欢猫", importance=50)
        second = self.store.add_memory("主人喜欢猫", importance=70)
        assert first is not None and second is not None
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(second["hits"], 2)
        self.assertEqual(len(self.store.memories()), 1)
        self.assertEqual(self.store.remove_memory("喜欢猫"), 1)
        self.assertEqual(self.store.memories(), [])

    def test_slang(self) -> None:
        self.store.add_slang("好耶", "表示赞同", "好耶！")
        self.store.add_slang("好耶", "非常赞同")
        terms = self.store.slang_terms()
        self.assertEqual(terms["好耶"]["count"], 2)
        self.assertEqual(terms["好耶"]["meaning"], "非常赞同")
        self.assertTrue(self.store.remove_slang("好耶"))
        self.assertFalse(self.store.remove_slang("好耶"))

    def test_habits_and_runtime(self) -> None:
        self.store.observe("group:1", "在吗？", face_count=1, hour=21)
        habit = self.store.habit("group:1")
        self.assertEqual(habit["count"], 1)
        self.assertEqual(habit["question"], 1)
        self.assertEqual(habit["faces"], 1)
        self.assertEqual(habit["hours"][21], 1)

        self.store.append_recent("group:1", "user", "在吗", name="小明")
        recent = self.store.recent("group:1")
        self.assertEqual(recent[-1]["name"], "小明")

        self.store.append_inbox("group:1", "user", "在吗", name="小明")
        self.assertEqual(len(self.store.inbox()), 1)
        self.store.clear_inbox(keep=0)
        self.assertEqual(self.store.inbox(), [])

        self.store.mark_seen("m1")
        self.assertTrue(self.store.seen("m1"))
        self.store.mark_compacted()
        self.store.flush()
        reloaded = store.JsonStore(self.tmp, PLUGIN / "persona.md")
        self.assertGreater(reloaded.runtime["last_compact_at"], 0)


class AnalysisTests(unittest.TestCase):
    def test_habit_summary(self) -> None:
        habit = {
            "count": 10,
            "chars": 80,
            "short": 8,
            "question": 4,
            "exclaim": 1,
            "ellipsis": 0,
            "faces": 5,
            "hours": [0] * 24,
            "samples": ["在吗", "好耶"],
        }
        habit["hours"][20] = 6
        summary = analysis.habit_summary(habit)
        self.assertIn("10 条", summary)
        self.assertIn("短句", summary)
        self.assertIn("表情", summary)
        self.assertGreater(analysis.habit_face_chance(habit), 0.2)

    def test_prompts(self) -> None:
        memory = analysis.memory_prompt([{"text": "主人喜欢猫"}])
        self.assertIn("主人喜欢猫", memory)
        terms = {
            "好耶": {"term": "好耶", "meaning": "赞同", "count": 3},
            "典": {"term": "典", "meaning": "经典", "count": 1},
        }
        slang = analysis.slang_prompt(terms, "好耶")
        self.assertTrue(slang.startswith("- 好耶"))
        prompt = analysis.build_system_prompt("人格", memory, slang, "习惯", 1200)
        self.assertIn("人格", prompt)
        self.assertIn("输出规则", prompt)
        self.assertLessEqual(len(prompt), 1400)

    def test_compaction_parsing(self) -> None:
        raw = '```json\n{"memories":["主人养猫"],"slang":[{"term":"好耶","meaning":"赞同"},{"term":"哈哈","meaning":"笑"}]}\n```'
        memories, slang = analysis.parse_compaction(raw)
        self.assertEqual(memories, ["主人养猫"])
        self.assertEqual(len(slang), 1)
        self.assertEqual(slang[0]["term"], "好耶")
        prompt = analysis.compaction_prompt(
            [{"name": "小明", "role": "user", "text": "好耶"}], ["旧词"]
        )
        self.assertIn("小明：好耶", prompt)
        self.assertIn("旧词", prompt)

    def test_compaction_salvages_truncated_json(self) -> None:
        raw = (
            '{"memories":["主人养了两只猫","主人喜欢冰美式"],'
            '"slang":[{"term":"好耶","meaning":"赞同"},{"term":"绝了","mean'
        )
        memories, slang = analysis.parse_compaction(raw)
        self.assertEqual(memories, ["主人养了两只猫", "主人喜欢冰美式"])
        self.assertEqual(slang[0]["term"], "好耶")
        self.assertTrue(analysis.looks_like_compaction(raw))

    def test_compaction_ignores_prose(self) -> None:
        memories, slang = analysis.parse_compaction("好的，我已经整理完了。")
        self.assertEqual(memories, [])
        self.assertEqual(slang, [])
        self.assertFalse(analysis.looks_like_compaction("好的，我已经整理完了。"))

    def test_compaction_short_prompt(self) -> None:
        records = [
            {"name": "小明", "role": "user", "text": f"第{index}句"}
            for index in range(20)
        ]
        full = analysis.compaction_prompt(records, ["旧词"])
        short = analysis.compaction_prompt(records, ["旧词"], short=True)
        self.assertLess(len(short), len(full))
        self.assertIn("小明：第19句", short)
        self.assertNotIn("小明：第7句", short)
        self.assertIn("最多 2 条", short)
        self.assertIn("旧词", short)

    def test_empty_reply_is_transient(self) -> None:
        self.assertTrue(
            analysis.transient_ai_error(
                "接口返回了空回复（finish_reason=length，completion_tokens=500）"
            )
        )
        self.assertFalse(analysis.transient_ai_error("接口返回 401。invalid api key"))


class CommandTests(unittest.TestCase):
    def test_parse(self) -> None:
        command = commands.parse_command("/allow add group:1", "/")
        assert command is not None
        self.assertEqual(command.name, "allow")
        self.assertEqual(command.args, ["add", "group:1"])
        self.assertIsNone(commands.parse_command("allow add", "/"))
        self.assertIsNotNone(commands.parse_command("／help", "/"))
        self.assertIn("/status", commands.help_text("/"))


class OneBotServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.seen: list[dict] = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                self.server.seen.append(
                    {
                        "path": self.path,
                        "auth": self.headers.get("Authorization", ""),
                        "body": body,
                    }
                )
                if body.get("fail"):
                    payload = {"status": "failed", "retcode": 100, "wording": "坏了"}
                else:
                    payload = {"status": "ok", "retcode": 0, "data": {"user_id": 1}}
                data = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.seen = self.seen
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)

    def test_call_and_qzone(self) -> None:
        client = onebot.OneBotClient(self.base, "token")
        data = client.get_login_info()
        self.assertEqual(data["user_id"], 1)
        self.assertEqual(self.seen[-1]["path"], "/get_login_info")
        self.assertEqual(self.seen[-1]["auth"], "Bearer token")

        client.publish_qzone("你好", 16, ["a.png"], ["123"])
        body = self.seen[-1]["body"]
        self.assertEqual(self.seen[-1]["path"], "/send_qzone_msg")
        self.assertEqual(body["ugc_right"], 16)
        self.assertEqual(body["images"], ["a.png"])
        self.assertEqual(body["target_uins"], ["123"])

    def test_qzone_detail_comment_and_custom_face(self) -> None:
        client = onebot.OneBotClient(self.base)
        client.qzone_detail("t1", "99999", 10, 20)
        body = self.seen[-1]["body"]
        self.assertEqual(self.seen[-1]["path"], "/get_qzone_msg_detail")
        self.assertEqual(body, {"tid": "t1", "target_uin": "99999", "pos": 10, "num": 20})

        client.comment_qzone("t1", "好看", "99999", ["b.png"])
        body = self.seen[-1]["body"]
        self.assertEqual(self.seen[-1]["path"], "/comment_qzone")
        self.assertEqual(body["content"], "好看")
        self.assertEqual(body["images"], ["b.png"])

        client.fetch_custom_face_detail(30)
        self.assertEqual(self.seen[-1]["path"], "/fetch_custom_face_detail")
        self.assertEqual(self.seen[-1]["body"], {"count": 30})

        # 默认请求全量收藏，不再卡在 50 或 200。
        client.fetch_custom_face_detail()
        self.assertEqual(self.seen[-1]["body"], {"count": 100000})

        client.send_custom_face("face-a", user_id="10001")
        body = self.seen[-1]["body"]
        self.assertEqual(self.seen[-1]["path"], "/send_custom_face")
        self.assertEqual(body, {"emoji_id": "face-a", "user_id": "10001"})

        client.send_custom_face("face-a", group_id="123456")
        self.assertEqual(
            self.seen[-1]["body"], {"emoji_id": "face-a", "group_id": "123456"}
        )
        with self.assertRaises(onebot.OneBotError):
            client.send_custom_face("")

    def test_error_raises(self) -> None:
        client = onebot.OneBotClient(self.base)
        with self.assertRaises(onebot.OneBotError):
            client.call("send_group_msg", {"fail": True})

    def test_event_server_signature(self) -> None:
        received: list[dict] = []
        server = onebot.EventServer(
            "127.0.0.1", 0, "/hook", "secret", on_event=received.append
        )
        port = server.start(port_attempts=1)
        try:
            url = f"http://127.0.0.1:{port}/hook"
            with urllib.request.urlopen(url, timeout=3) as response:
                self.assertEqual(response.status, 200)

            payload = json.dumps({"post_type": "message"}).encode()
            request = urllib.request.Request(
                url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(request, timeout=3)
            self.assertEqual(ctx.exception.code, 401)
            ctx.exception.close()

            signature = hmac.new(b"secret", payload, hashlib.sha1).hexdigest()
            request = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json", "X-Signature": signature},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=3) as response:
                self.assertEqual(response.status, 200)

            # SnowLuma 实际发送的是 "sha1=<hex>"，必须和裸十六进制都兼容。
            payload = json.dumps({"post_type": "message", "seq": 2}).encode()
            signature = "sha1=" + hmac.new(b"secret", payload, hashlib.sha1).hexdigest()
            request = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json", "X-Signature": signature},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=3) as response:
                self.assertEqual(response.status, 200)
            self.assertEqual(
                received, [{"post_type": "message"}, {"post_type": "message", "seq": 2}]
            )

            payload = json.dumps({"post_type": "message", "seq": 3}).encode()
            request = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json", "X-Signature": "sha1=deadbeef"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(request, timeout=3)
            self.assertEqual(ctx.exception.code, 401)
            ctx.exception.close()
        finally:
            server.stop()


class ServiceTests(unittest.TestCase):
    def make_service(self, settings: dict | None = None):
        api = FakeAPI(
            {
                "owner_qq": "10001",
                "allow_groups": ["123456"],
                "auto_face": False,
                "face_probability": 0,
                "sticker_probability": 0,
                **dict(settings or {}),
            }
        )
        service = QQBridgeService(api)
        service.client = FakeClient()
        service.started = True
        return api, service

    def test_normalize_settings(self) -> None:
        settings = normalize_settings(
            {
                "http_port": "99999",
                "reply_chance": "9",
                "allow_private": "123, 456，789",
                "face_ids": ["14", "x", "999"],
                "qzone_permission": "乱写",
                "group_trigger": "all",
                "memory_enabled": "off",
                "watch_users": "22222, 33333，22222",
                "qzone_auto_reply": "on",
                "qzone_reply_interval": "0",
                "qzone_reply_max": "99",
                "custom_face_ids": ["face-a", " face-b ", "face-a"],
                "custom_face_probability": "9",
            }
        )
        self.assertEqual(settings["http_port"], 65535)
        self.assertEqual(settings["reply_chance"], 1.0)
        self.assertEqual(settings["allow_private"], ["123", "456", "789"])
        self.assertEqual(settings["face_ids"], ["14", "999"])
        self.assertEqual(settings["qzone_permission"], "friends")
        self.assertEqual(settings["group_trigger"], "all")
        self.assertFalse(settings["memory_enabled"])
        self.assertEqual(settings["watch_users"], ["22222", "33333"])
        self.assertTrue(settings["qzone_auto_reply"])
        self.assertEqual(settings["qzone_reply_interval"], 1)
        self.assertEqual(settings["qzone_reply_max"], 10)
        self.assertEqual(settings["custom_face_ids"], ["face-a", "face-b"])
        self.assertEqual(settings["custom_face_probability"], 1.0)

    def test_sticker_items_normalize_and_match(self) -> None:
        # 旧版只有 sticker_paths 时，自动迁移成“全部可用、无注释”。
        migrated = normalize_settings(
            {"sticker_paths": ["C:/stickers/a.png", "C:/stickers/b.png"]}
        )
        self.assertEqual(
            migrated["sticker_items"],
            [
                {"path": "C:/stickers/a.png", "enabled": True, "note": ""},
                {"path": "C:/stickers/b.png", "enabled": True, "note": ""},
            ],
        )
        self.assertEqual(
            migrated["sticker_paths"], ["C:/stickers/a.png", "C:/stickers/b.png"]
        )

        normalized = normalize_settings(
            {
                "sticker_items": [
                    {"path": "C:/stickers/a.png", "enabled": False, "note": "生气"},
                    {"path": "C:/stickers/b.png", "enabled": True, "note": "开心"},
                    "C:/stickers/b.png",
                ]
            }
        )
        self.assertEqual(
            normalized["sticker_items"],
            [
                {"path": "C:/stickers/a.png", "enabled": False, "note": "生气"},
                {"path": "C:/stickers/b.png", "enabled": True, "note": "开心"},
            ],
        )
        self.assertEqual(normalized["sticker_paths"], ["C:/stickers/b.png"])

        api, service = self.make_service(
            {"sticker_items": normalized["sticker_items"], "sticker_probability": 0.0}
        )
        self.assertEqual(service._match_sticker("开心"), "C:/stickers/b.png")
        self.assertEqual(service._match_sticker("b.png"), "C:/stickers/b.png")
        self.assertEqual(service._match_sticker("生气"), "")
        prompt = service._sticker_prompt()
        self.assertIn("b.png（开心）", prompt)
        self.assertNotIn("a.png", prompt)
        _, images = service._pick_extras("group:123456", "好耶", "b")
        self.assertEqual(images, ["C:/stickers/b.png"])
        self.assertEqual(len(api.chat_calls), 0)

    def test_custom_face_selection_and_notes(self) -> None:
        default_all = normalize_settings({"custom_face_ids": []})
        self.assertFalse(default_all["custom_face_use_all"])
        explicit = normalize_settings({"custom_face_ids": ["face-a"]})
        self.assertFalse(explicit["custom_face_use_all"])
        cleared = normalize_settings(
            {"custom_face_ids": [], "custom_face_use_all": True}
        )
        self.assertFalse(cleared["custom_face_use_all"])
        notes = normalize_settings(
            {
                "custom_face_notes": {"face-a": "  撒娇   用  ", "": "x"},
                "custom_face_descs": {"face-a": "  软软   猫  ", "": "x"},
            }
        )
        self.assertEqual(notes["custom_face_notes"], {"face-a": "撒娇 用"})
        self.assertEqual(notes["custom_face_descs"], {"face-a": "软软 猫"})

        api, service = self.make_service(
            {
                "custom_face_enabled": True,
                "custom_face_probability": 1.0,
                "custom_face_ids": ["face-a", "face-b"],
                "custom_face_notes": {"face-a": "撒娇用"},
                "custom_face_descs": {"face-a": "软猫"},
            }
        )
        service._custom_faces = [
            {"emoji_id": "face-a", "desc": "猫猫", "url": ""},
            {"emoji_id": "face-b", "desc": "大笑", "url": ""},
        ]
        prompt = service._sticker_prompt()
        self.assertIn("face-a（撒娇用）", prompt)
        self.assertIn("face-b（大笑）", prompt)
        self.assertEqual(service._pick_custom_face("撒娇用"), "face-a")
        self.assertEqual(service._pick_custom_face("软猫"), "face-a")
        self.assertEqual(service._pick_custom_face("大笑"), "face-b")
        self.assertEqual(service._pick_custom_face("不存在"), "")

    def test_all_custom_faces_are_listed_in_prompt(self) -> None:
        ids = [f"face-{index:03d}" for index in range(260)]
        api, service = self.make_service(
            {
                "custom_face_enabled": True,
                "custom_face_ids": ids,
                "custom_face_probability": 0.0,
            }
        )
        service._custom_faces = [
            {"emoji_id": emoji_id, "desc": "", "url": ""} for emoji_id in ids
        ]
        prompt = service._sticker_prompt()
        self.assertIn(ids[0], prompt)
        self.assertIn(ids[-1], prompt)
        self.assertEqual(len(service._custom_face_ids()), 260)

    def test_whitelist(self) -> None:
        api, service = self.make_service()
        self.assertTrue(service.is_allowed("group:123456"))
        self.assertTrue(service.is_allowed("private:10001"))
        self.assertFalse(service.is_allowed("private:22222"))
        result = service._allow_target("private", "22222", add=True)
        self.assertIn("已加入", result)
        self.assertTrue(service.is_allowed("private:22222"))
        self.assertEqual(api.saved[-1]["allow_private"][-1], "22222")
        service._allow_target("private", "22222", add=False)
        self.assertFalse(service.is_allowed("private:22222"))

    def test_whitelist_notes(self) -> None:
        api, service = self.make_service()
        result = service.allow_target_text("private", "22222", True, "  室友   小明 ")
        self.assertIn("室友 小明", result)
        self.assertEqual(service.allow_notes()["private:22222"], "室友 小明")
        self.assertEqual(api.saved[-1]["allow_notes"]["private:22222"], "室友 小明")

        result = service.set_allow_note("private", "22222", "隔壁宿舍")
        self.assertIn("已保存", result)
        self.assertEqual(service.allow_note("private", "22222"), "隔壁宿舍")
        self.assertIn("没有这个号", service.set_allow_note("private", "66666", "x"))

        service.allow_target_text("private", "22222", False)
        self.assertNotIn("private:22222", service.allow_notes())

    def test_normalize_whitelist_notes(self) -> None:
        settings = normalize_settings(
            {
                "allow_private": ["123"],
                "allow_groups": ["456"],
                "allow_notes": {
                    "private:123": " 小明 ",
                    "群:456": "摸鱼群",
                    "private:999": "已经不在白名单",
                    "bad": "x",
                },
            }
        )
        self.assertEqual(
            settings["allow_notes"],
            {"private:123": "小明", "group:456": "摸鱼群"},
        )

    def test_allow_command_with_note(self) -> None:
        api, service = self.make_service()
        service._on_event_main(private_event("/allow add 33333 同事", message_id=7))
        self.assertTrue(service.client.event.wait(2))
        self.assertEqual(service.allow_note("private", "33333"), "同事")
        self.assertIn("同事", service.client.sent[-1][1][0]["data"]["text"])

        service._on_event_main(private_event("/allow list", message_id=8))
        self.assertTrue(service.client.event.wait(2))
        self.assertIn("33333（同事）", service.client.sent[-1][1][0]["data"]["text"])

    def test_allow_target_parsing(self) -> None:
        self.assertEqual(_parse_allow_target("group:123"), ("group", "123"))
        self.assertEqual(_parse_allow_target("群:456"), ("group", "456"))
        self.assertEqual(_parse_allow_target("private:789"), ("private", "789"))
        self.assertEqual(_parse_allow_target("321"), ("private", "321"))
        self.assertEqual(_parse_allow_target("abc"), ("invalid", ""))

    def test_reply_flow(self) -> None:
        api, service = self.make_service()
        service._on_event_main(group_event("在吗"))
        self.assertTrue(service.client.event.wait(2))
        conversation, segments = service.client.sent[-1]
        self.assertEqual(conversation, "group:123456")
        self.assertEqual(segments[0]["data"]["text"], "好的。")
        self.assertTrue(api.chat_calls)
        system = api.chat_calls[-1][0]["content"]
        self.assertIn("人格卡", system)
        self.assertEqual(service.store.recent("group:123456")[-1]["role"], "assistant")

    def test_ignores_unknown_and_duplicates(self) -> None:
        api, service = self.make_service()
        stranger = private_event("你好", user_id=55555)
        service._on_event_main(stranger)
        self.assertFalse(api.chat_calls)

        payload = group_event("在吗", message_id=42)
        service._on_event_main(payload)
        service._on_event_main(payload)
        self.assertEqual(len(api.chat_calls), 1)

    def test_watch_user_private_and_group_trigger(self) -> None:
        api, service = self.make_service(
            {"watch_users": ["55555"], "reply_chance": 0.0}
        )
        # 盯人私聊：不在白名单也能直接回复，不需要 @ 或叫名字。
        service._on_event_main(private_event("在吗", user_id=55555, message_id=101))
        self.assertTrue(service.client.event.wait(2))
        self.assertEqual(service.client.sent[-1][0], "private:55555")
        self.assertEqual(len(api.chat_calls), 1)

        # 「需要 @ 或叫名字」的群里，盯人也不能绕过触发条件。
        service.client.event.clear()
        payload = group_event("随便说说", message_id=102)
        payload["user_id"] = 55555
        payload["message"] = [{"type": "text", "data": {"text": "随便说说"}}]
        service._on_event_main(payload)
        self.assertFalse(service.client.event.wait(0.2))
        self.assertEqual(len(api.chat_calls), 1)

        # 被 @ 后照常回复。
        service.client.event.clear()
        service._on_event_main(group_event("随便说说", message_id=103))
        self.assertTrue(service.client.event.wait(2))
        self.assertEqual(service.client.sent[-1][0], "group:123456")
        self.assertEqual(len(api.chat_calls), 2)

        # “所有消息都可以接”时，盯人仍然免概率直接回复。
        service.settings["group_trigger"] = "all"
        service.client.event.clear()
        chance_zero = group_event("随便说说", message_id=104)
        chance_zero["user_id"] = 55555
        chance_zero["message"] = [{"type": "text", "data": {"text": "随便说说"}}]
        service._on_event_main(chance_zero)
        self.assertTrue(service.client.event.wait(2))
        self.assertEqual(len(api.chat_calls), 3)

        # 盯人在非白名单群里：不响应。
        service.client.event.clear()
        outsider = group_event("随便说说", message_id=105)
        outsider["group_id"] = 999999
        outsider["user_id"] = 55555
        outsider["message"] = [{"type": "text", "data": {"text": "随便说说"}}]
        service._on_event_main(outsider)
        self.assertFalse(service.client.event.wait(0.2))
        self.assertEqual(len(api.chat_calls), 3)

    def test_watch_user_management(self) -> None:
        api, service = self.make_service()
        self.assertIn("已开始", service.watch_add(" 55 555 "))
        self.assertIn("55555", service.watch_items())
        self.assertEqual(api.saved[-1]["watch_users"], ["55555"])
        self.assertIn("已经在", service.watch_add("55555"))
        self.assertIn("已取消", service.watch_remove("55555"))
        self.assertEqual(service.watch_items(), [])

    def test_qzone_auto_reply_baseline_and_new_comment(self) -> None:
        api, service = self.make_service(
            {
                "qzone_auto_reply": True,
                "qzone_reply_interval": 1,
                "qzone_reply_max": 3,
            }
        )
        client = service.client
        client.qzone_posts = [
            {"tid": "t1", "content": "今天的猫", "comment_num": 2}
        ]
        client.qzone_details["t1"] = [
            {"comment_id": "self", "uin": "99999", "name": "小猫", "content": "我自己的评论"},
            {"comment_id": "c1", "uin": "10001", "name": "小明", "content": "好可爱"},
        ]

        all_ids, candidates = service._collect_qzone_candidates(client)
        self.assertEqual(all_ids, ["self", "c1"])
        self.assertEqual([item["comment_id"] for item in candidates], ["c1"])

        # 第一次扫描只建立基线，不回复旧评论。
        service._finish_qzone_scan(all_ids, candidates, "")
        self.assertTrue(service.store.qzone_baseline_done())
        self.assertFalse(client.qzone_comments)
        self.assertTrue(service.store.qzone_replied("c1"))

        # 新评论才回复，并带上 AI 生成的内容。
        client.qzone_posts[0]["comment_num"] = 3
        client.qzone_details["t1"].append(
            {"comment_id": "c2", "uin": "10002", "name": "小红", "content": "猫猫呢"}
        )
        all_ids, candidates = service._collect_qzone_candidates(client)
        self.assertEqual([item["comment_id"] for item in candidates], ["c2"])
        api.reply = "它刚睡醒。"
        client.event.clear()
        service._finish_qzone_scan(all_ids, candidates, "")
        deadline = time.time() + 2
        while time.time() < deadline and not client.qzone_comments:
            time.sleep(0.02)
        self.assertEqual(client.qzone_comments[-1]["tid"], "t1")
        self.assertEqual(client.qzone_comments[-1]["content"], "它刚睡醒。")
        self.assertIn("小红", api.chat_calls[-1][1]["content"])
        self.assertIn("猫猫呢", api.chat_calls[-1][1]["content"])

        service._after_qzone_post(candidates[0], True, "")
        self.assertTrue(service.store.qzone_replied("c2"))

    def test_qzone_auto_reply_disabled_does_nothing(self) -> None:
        api, service = self.make_service({"qzone_auto_reply": False})
        service._maybe_qzone_auto_reply()
        self.assertFalse(service._qzone_checking)

    def test_custom_face_pick_and_send(self) -> None:
        api, service = self.make_service(
            {
                "custom_face_enabled": True,
                "custom_face_probability": 1.0,
                "custom_face_ids": ["face-a"],
            }
        )
        self.assertEqual(service._pick_custom_face(), "face-a")
        service._on_event_main(private_event("你好", message_id=201))
        deadline = time.time() + 2
        while time.time() < deadline and not service.client.custom_face_sent:
            time.sleep(0.02)
        self.assertEqual(
            service.client.custom_face_sent[-1],
            {"emoji_id": "face-a", "group_id": "", "user_id": "10001"},
        )

        service._on_event_main(group_event("在吗", message_id=202))
        deadline = time.time() + 2
        while time.time() < deadline and len(service.client.custom_face_sent) < 2:
            time.sleep(0.02)
        self.assertEqual(
            service.client.custom_face_sent[-1],
            {"emoji_id": "face-a", "group_id": "123456", "user_id": ""},
        )

        service.settings["custom_face_probability"] = 0.0
        self.assertEqual(service._pick_custom_face(), "")
        service.settings["custom_face_probability"] = 1.0
        service.settings["custom_face_ids"] = []
        service.settings["custom_face_use_all"] = True
        service._custom_faces = [{"emoji_id": "face-b", "desc": "", "url": ""}]
        # 读取过但没勾选的表情不能自动放行，即使旧配置里 use_all 还是 true。
        self.assertEqual(service._pick_custom_face(), "")
        service.settings["custom_face_ids"] = ["face-b"]
        self.assertEqual(service._pick_custom_face(), "face-b")

    def test_parse_custom_faces(self) -> None:
        faces = _parse_custom_faces(
            [
                {"emoji_id": "a", "desc": "猫猫"},
                {"emojiId": "b"},
                {"emoji_id": "a", "desc": "重复"},
                {"id": "c", "url": "http://x"},
                "d",
                "",
            ]
        )
        self.assertEqual([item["emoji_id"] for item in faces], ["a", "b", "c", "d"])
        self.assertEqual(faces[0]["desc"], "猫猫")

        many = [
            {"emoji_id": f"face-{index:03d}", "desc": ""} for index in range(350)
        ]
        self.assertEqual(len(_parse_custom_faces(many)), 350)

    def test_owner_command(self) -> None:
        api, service = self.make_service()
        service._on_event_main(private_event("/allow add 22222"))
        self.assertTrue(service.client.event.wait(2))
        self.assertIn("22222", service.settings["allow_private"])
        self.assertEqual(api.saved[-1]["allow_private"][-1], "22222")
        self.assertIn("已加入白名单", service.client.sent[-1][1][0]["data"]["text"])

    def test_qzone(self) -> None:
        api, service = self.make_service({"qzone_enabled": False})
        service._on_event_main(private_event("/qzone 今天天气不错"))
        self.assertTrue(service.client.event.wait(2))
        self.assertIn("还没开启", service.client.sent[-1][1][0]["data"]["text"])

        service.settings["qzone_enabled"] = True
        service._on_event_main(private_event("/qzone 今天天气不错", message_id=3))
        deadline = time.time() + 2
        while time.time() < deadline and not service.client.qzone:
            time.sleep(0.02)
        self.assertTrue(service.client.qzone)
        self.assertEqual(service.client.qzone[-1]["content"], "今天天气不错")
        self.assertEqual(service.client.qzone[-1]["ugc_right"], 4)

    def test_compaction(self) -> None:
        api, service = self.make_service()
        for index in range(5):
            service.store.append_inbox("group:1", "user", f"消息{index}", name="小明")
        api.reply = '{"memories":["主人喜欢猫"],"slang":[{"term":"好耶","meaning":"赞同"}]}'
        service._maybe_compact(force=True)
        self.assertFalse(service._compacting)
        self.assertEqual(len(api.chat_calls), 1)
        self.assertIn("主人喜欢猫", [item["text"] for item in service.store.memories()])
        self.assertIn("好耶", service.store.slang_terms())
        self.assertEqual(len(service.store.inbox()), 3)

    def test_compaction_keeps_inbox_when_reply_is_prose(self) -> None:
        api, service = self.make_service()
        for index in range(5):
            service.store.append_inbox("group:1", "user", f"消息{index}", name="小明")
        api.reply = "好的，我整理好了。"
        messages: list[str] = []
        service._maybe_compact(force=True, callback=messages.append)
        self.assertFalse(service._compacting)
        self.assertEqual(len(service.store.inbox()), 5)
        self.assertTrue(any("没有返回可用的 JSON" in line for line in api.logs))
        self.assertTrue(messages[-1].startswith("整理失败"))

    def test_compaction_accepts_empty_result(self) -> None:
        api, service = self.make_service()
        for index in range(3):
            service.store.append_inbox("group:1", "user", f"消息{index}")
        api.reply = '{"memories": [], "slang": []}'
        service._maybe_compact(force=True)
        self.assertFalse(service._compacting)
        self.assertEqual(len(service.store.inbox()), 3)
        self.assertTrue(any("没有新的可记内容" in line for line in api.logs))

    def test_compaction_retries_transient_error(self) -> None:
        api, service = self.make_service()
        for index in range(5):
            service.store.append_inbox("group:1", "user", f"消息{index}")
        api.chat_error = "网络连接失败：timed out"
        service._maybe_compact(force=True)
        self.assertEqual(len(api.chat_calls), 2)
        self.assertFalse(service._compacting)
        self.assertEqual(len(service.store.inbox()), 5)

    def test_format_qzone(self) -> None:
        self.assertIn("今天的猫", _format_qzone([{"tid": "1", "content": "今天的猫"}]))
        self.assertIn("没有读到", _format_qzone(None))

    def test_apply_settings_and_snapshot(self) -> None:
        api, service = self.make_service({"http_port": 18766})
        service.started = False
        result = service.apply_settings({"owner_qq": "88888", "http_port": 18777})
        self.assertTrue(result["ok"])
        self.assertEqual(service.settings["owner_qq"], "88888")
        self.assertEqual(api.settings["owner_qq"], "88888")
        self.assertEqual(service.settings["http_port"], 18777)

        restarted = []
        service.started = True
        service._rebuild_link = lambda: restarted.append(True) or "已重启"
        result = service.apply_settings({"http_port": 18778})
        self.assertTrue(restarted)
        self.assertEqual(result["message"], "已重启")
        self.assertEqual(service.settings["http_port"], 18778)

        snapshot = service.snapshot()
        self.assertTrue(snapshot["started"])
        self.assertEqual(snapshot["owner_qq"], "88888")
        self.assertIn("18778", snapshot["event_url"])

    def test_ui_content_helpers(self) -> None:
        api, service = self.make_service()
        service.set_persona_text("# 新人格\n\n说话像猫。")
        self.assertIn("说话像猫", service.persona_text())
        with self.assertRaises(ValueError):
            service.set_persona_text("")

        service.add_memory_text("主人喜欢冰美式")
        service.add_memory_text("主人养了一只叫年糕的猫")
        self.assertEqual(len(service.memory_items()), 2)
        service.remove_memory_text("冰美式")
        self.assertEqual(len(service.memory_items()), 1)

        service.add_slang_text("yyds", "永远的神")
        self.assertEqual(service.slang_items()[0]["term"], "yyds")
        service.remove_slang_text("yyds")
        self.assertEqual(service.slang_items(), [])

        result = service.allow_target_text("group", "group: 999 888", True)
        self.assertIn("已加入", result)
        self.assertIn("999888", service.allow_items()["group"])
        service.allow_target_text("group", "999888", False)
        self.assertNotIn("999888", service.allow_items()["group"])
        self.assertIn("数字", service.allow_target_text("private", "abc", True))

    def test_ui_habits_and_compact_callback(self) -> None:
        api, service = self.make_service()
        service.store.observe("group:123456", "在吗", 1)
        rows = service.habit_rows()
        self.assertEqual(rows[0]["conversation"], "group:123456")
        self.assertEqual(rows[0]["count"], 1)

        messages = []
        service.compact_now(messages.append)
        self.assertTrue(messages)
        self.assertIn("太少", messages[-1])

    def test_remove_habit(self) -> None:
        api, service = self.make_service()
        service.store.observe("group:1", "在吗")
        service.store.observe("private:2", "你好")
        self.assertTrue(service.remove_habit("group:1").startswith("已删除"))
        self.assertEqual(
            [row["conversation"] for row in service.habit_rows()], ["private:2"]
        )
        self.assertIn("没找到", service.remove_habit("group:1"))

    def test_ui_send_and_qzone_guards(self) -> None:
        api, service = self.make_service({"qzone_enabled": False})
        messages = []
        service.send_test("private:33333", "你好", lambda ok, text: messages.append((ok, text)))
        self.assertFalse(messages[-1][0])
        self.assertIn("白名单", messages[-1][1])

        qzone_messages = []
        service.qzone_action(
            "publish", "测试", lambda ok, text: qzone_messages.append((ok, text))
        )
        self.assertFalse(qzone_messages[-1][0])
        self.assertIn("打开", qzone_messages[-1][1])


if __name__ == "__main__":
    unittest.main()
