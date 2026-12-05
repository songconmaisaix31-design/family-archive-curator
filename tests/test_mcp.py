"""测试：MCP 协议与工具注册表。"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from curator.mcp import protocol  # noqa: E402
from curator.mcp.registry import SchemaError, ToolRegistry, validate  # noqa: E402


class TestRegistry(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = ToolRegistry()

        def handler(args):
            return {"echo": args.get("x")}

        self.registry.register(
            name="demo.echo",
            description="回显",
            input_schema={
                "type": "object",
                "properties": {"x": {"type": "integer", "minimum": 0}},
                "required": ["x"],
            },
            handler=handler,
        )

    def test_valid_call(self) -> None:
        self.assertEqual(self.registry.call("demo.echo", {"x": 3}), {"echo": 3})

    def test_missing_required(self) -> None:
        with self.assertRaises(SchemaError):
            self.registry.call("demo.echo", {})

    def test_wrong_type(self) -> None:
        with self.assertRaises(SchemaError):
            self.registry.call("demo.echo", {"x": "abc"})

    def test_bool_rejected_for_integer(self) -> None:
        with self.assertRaises(SchemaError):
            self.registry.call("demo.echo", {"x": True})

    def test_minimum_enforced(self) -> None:
        with self.assertRaises(SchemaError):
            self.registry.call("demo.echo", {"x": -1})

    def test_unknown_tool(self) -> None:
        with self.assertRaises(KeyError):
            self.registry.call("nope.nope", {})

    def test_duplicate_registration_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.registry.register("demo.echo", "dup", {"type": "object"}, lambda a: a)

    def test_name_must_be_namespaced(self) -> None:
        with self.assertRaises(ValueError):
            self.registry.register("plain", "d", {"type": "object"}, lambda a: a)

    def test_enum_validation(self) -> None:
        schema = {"type": "object", "properties": {"k": {"type": "string", "enum": ["a", "b"]}}}
        validate({"k": "a"}, schema)
        with self.assertRaises(SchemaError):
            validate({"k": "c"}, schema)

    def test_additional_properties_rejected(self) -> None:
        schema = {
            "type": "object",
            "properties": {"a": {"type": "string"}},
            "additionalProperties": False,
        }
        with self.assertRaises(SchemaError):
            validate({"a": "x", "b": "y"}, schema)

    def test_describe_all_is_sorted(self) -> None:
        self.registry.register("aaa.x", "d", {"type": "object"}, lambda a: a)
        names = [t["name"] for t in self.registry.describe_all()]
        self.assertEqual(names, sorted(names))


class TestProtocol(unittest.TestCase):
    def test_initialize_result_shape(self) -> None:
        result = protocol.make_initialize_result()
        self.assertEqual(result["protocolVersion"], protocol.PROTOCOL_VERSION)
        self.assertIn("tools", result["capabilities"])
        self.assertEqual(result["serverInfo"]["name"], protocol.SERVER_NAME)

    def test_error_shape(self) -> None:
        err = protocol.make_error(1, protocol.INVALID_PARAMS, "bad")
        self.assertEqual(err["error"]["code"], protocol.INVALID_PARAMS)
        self.assertNotIn("result", err)

    def test_read_write_line_json_roundtrip(self) -> None:
        payload = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
        buf = io.BytesIO(json.dumps(payload).encode() + b"\n")
        self.assertEqual(protocol.read_message(buf), payload)

        out = io.BytesIO()
        protocol.write_message(out, payload)
        self.assertTrue(out.getvalue().endswith(b"\n"))
        self.assertEqual(json.loads(out.getvalue()), payload)

    def test_read_write_framed_roundtrip(self) -> None:
        payload = {"jsonrpc": "2.0", "id": 2, "result": {"ok": True}}
        out = io.BytesIO()
        protocol.write_message(out, payload, framed=True)
        self.assertTrue(out.getvalue().startswith(b"Content-Length:"))
        out.seek(0)
        self.assertEqual(protocol.read_message(out), payload)

    def test_read_message_eof_returns_none(self) -> None:
        self.assertIsNone(protocol.read_message(io.BytesIO(b"")))

    def test_read_bad_json_raises_rpc_error(self) -> None:
        with self.assertRaises(protocol.RpcError):
            protocol.read_message(io.BytesIO(b"{not json\n"))

    def test_tool_result_wraps_text(self) -> None:
        result = protocol.tool_result({"a": 1})
        self.assertEqual(result["content"][0]["type"], "text")
        self.assertFalse(result["isError"])
        self.assertEqual(json.loads(result["content"][0]["text"]), {"a": 1})


class TestServerIntegration(unittest.TestCase):
    """端到端：通过 stdin/stdout 驱动真实 MCP server。"""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old_env = {k: __import__("os").environ.get(k) for k in
                         ("CURATOR_DB", "CURATOR_LIBRARY", "CURATOR_OUT")}
        __import__("os").environ["CURATOR_DB"] = str(self.root / "m.db")
        __import__("os").environ["CURATOR_LIBRARY"] = str(self.root / "lib")
        __import__("os").environ["CURATOR_OUT"] = str(self.root / "out")

    def tearDown(self) -> None:
        for key, value in self._old_env.items():
            if value is None:
                __import__("os").environ.pop(key, None)
            else:
                __import__("os").environ[key] = value
        self.tmp.cleanup()

    def _run(self, messages: list[dict]) -> list[dict]:
        from curator.mcp.server import serve

        stdin = io.BytesIO(b"".join(json.dumps(m).encode() + b"\n" for m in messages))
        stdout = io.BytesIO()

        class _Cfg:
            pass

        from curator.config import load_config

        cfg = load_config(env_file=self.root / "no-such.env")
        serve(cfg, stdin=stdin, stdout=stdout)

        return [json.loads(line) for line in stdout.getvalue().decode().splitlines() if line.strip()]

    def test_initialize_and_tools_list(self) -> None:
        replies = self._run(
            [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            ]
        )
        self.assertEqual(len(replies), 2)
        self.assertEqual(replies[0]["result"]["serverInfo"]["name"], protocol.SERVER_NAME)
        names = {t["name"] for t in replies[1]["result"]["tools"]}
        self.assertEqual(
            names,
            {
                "library.scan",
                "memory.write",
                "memory.recall",
                "memory.state",
                "ledger.append",
                "ledger.read",
                "curator.run_step",
            },
        )

    def test_ping(self) -> None:
        replies = self._run([{"jsonrpc": "2.0", "id": 9, "method": "ping"}])
        self.assertEqual(replies[0]["result"], {})

    def test_unknown_method(self) -> None:
        replies = self._run([{"jsonrpc": "2.0", "id": 3, "method": "nope/nope"}])
        self.assertEqual(replies[0]["error"]["code"], protocol.METHOD_NOT_FOUND)

    def test_unknown_tool(self) -> None:
        replies = self._run(
            [{"jsonrpc": "2.0", "id": 4, "method": "tools/call",
              "params": {"name": "no.such", "arguments": {}}}]
        )
        self.assertEqual(replies[0]["error"]["code"], protocol.METHOD_NOT_FOUND)

    def test_invalid_params(self) -> None:
        replies = self._run(
            [{"jsonrpc": "2.0", "id": 5, "method": "tools/call",
              "params": {"name": "memory.write", "arguments": {"kind": "photo"}}}]
        )
        self.assertEqual(replies[0]["error"]["code"], protocol.INVALID_PARAMS)

    def test_bad_jsonrpc_version(self) -> None:
        replies = self._run([{"jsonrpc": "1.0", "id": 6, "method": "ping"}])
        self.assertEqual(replies[0]["error"]["code"], protocol.INVALID_REQUEST)

    def test_notification_gets_no_reply(self) -> None:
        replies = self._run(
            [
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 7, "method": "ping"},
            ]
        )
        self.assertEqual(len(replies), 1)
        self.assertEqual(replies[0]["id"], 7)

    def test_tool_call_roundtrip(self) -> None:
        replies = self._run(
            [{"jsonrpc": "2.0", "id": 8, "method": "tools/call",
              "params": {"name": "memory.write",
                         "arguments": {"run_id": "r1", "kind": "meta", "key": "k", "payload": {"a": 1}}}}]
        )
        content = replies[0]["result"]
        self.assertFalse(content["isError"])
        self.assertEqual(json.loads(content["content"][0]["text"])["key"], "k")

    def test_library_scan_missing_dir_returns_error_not_crash(self) -> None:
        replies = self._run(
            [{"jsonrpc": "2.0", "id": 10, "method": "tools/call",
              "params": {"name": "library.scan", "arguments": {}}},
             {"jsonrpc": "2.0", "id": 11, "method": "ping"}]
        )
        # 第一个请求报错，但服务端不崩，第二个仍正常响应
        self.assertIn("error", replies[0])
        self.assertEqual(replies[1]["result"], {})


if __name__ == "__main__":
    unittest.main()
