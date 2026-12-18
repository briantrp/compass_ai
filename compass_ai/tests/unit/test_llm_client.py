from __future__ import annotations

import json
import time
from pathlib import Path
from unittest.mock import patch

import httpx
from frappe.tests import UnitTestCase

from compass_ai.exceptions import (
	ProviderAuthError,
	ProviderBadResponse,
	ProviderContentFilter,
	ProviderContextLength,
	ProviderRateLimit,
	ProviderTimeout,
	ProviderUnreachable,
	StoppedByUser,
)
from compass_ai.llm import client as client_mod
from compass_ai.llm.cancel import CancelToken
from compass_ai.llm.client import LLMClient, ToolCallAssembler, iter_sse
from compass_ai.tests.llm_mock import FakeLLM, sse_lines
from compass_ai.types import ChatMessage, ChatOptions, ProviderConfig, ToolCall

FIXTURE = Path(__file__).parent.parent / "fixtures" / "chat_stream.sse"
KEY = "SECRET-KEY-123"
OPTS = ChatOptions(max_tokens=100, temperature=0.2)
MSGS = [ChatMessage("user", "hi")]


def _config(dimension: int | None = None) -> ProviderConfig:
	return ProviderConfig("prov", "https://p.example/v1", "m1", "chat", KEY, dimension=dimension)


def _client(handler, *, cancel=None, sleep=lambda s: None, clock=time.monotonic, dimension=None):
	http = httpx.Client(transport=httpx.MockTransport(handler), base_url="https://p.example")
	return LLMClient(_config(dimension), http, cancel=cancel, sleep=sleep, clock=clock)


def _stream(handler=None, **kw):
	body = FIXTURE.read_bytes()
	handler = handler or (lambda req: httpx.Response(200, content=body))
	return list(_client(handler, **kw).chat_stream(MSGS, OPTS))


class TestSSE(UnitTestCase):
	def test_iter_sse_skips_comments_and_events_and_stops_at_done(self):
		lines = [": hi", "event: x", 'data: {"a":1}', "", "data: [DONE]", 'data: {"late":1}']
		self.assertEqual(list(iter_sse(lines)), ['{"a":1}'])

	def test_fixture_decomposes(self):
		data = list(iter_sse(FIXTURE.read_text().splitlines()))
		self.assertEqual(len(data), 8)

	def test_decompose_speed_4000_tokens(self):
		line = 'data: {"choices":[{"delta":{"content":"ab "}}]}'
		started = time.perf_counter()
		for d in iter_sse([line] * 4000):
			client_mod.wire.parse_chunk(d)
		self.assertLess(time.perf_counter() - started, 0.5)  # target 50 ms, CI machines are slower


class TestChatStream(UnitTestCase):
	def test_events_and_tool_calls(self):
		events = _stream()
		kinds = [e.kind for e in events]
		self.assertEqual(kinds.count("text"), 2)
		self.assertIn("reasoning", kinds)
		self.assertEqual("".join(e.text for e in events if e.kind == "text"), "Der Himmel ist blau.")
		usage = next(e for e in events if e.kind == "usage")
		self.assertEqual((usage.tokens_in, usage.tokens_out), (12, 7))
		self.assertEqual(next(e for e in events if e.kind == "finish").finish_reason, "tool_calls")
		asm = ToolCallAssembler()
		for e in events:
			asm.add(e)
		self.assertEqual(asm.calls(), (ToolCall("call_a", "lookup", '{"q":"farbe"}'),))

	def test_assembler_defaults_id(self):
		from compass_ai.types import StreamEvent

		asm = ToolCallAssembler()
		asm.add(StreamEvent("tool_call", text="{}", call_index=2, call_name="n"))
		asm.add(StreamEvent("text", text="ignored"))
		self.assertEqual(asm.calls()[0].id, "call_2")

	def test_payload_and_headers(self):
		seen = {}

		def handler(req):
			seen["path"] = req.url.path
			seen["auth"] = req.headers["authorization"]
			seen["body"] = json.loads(req.content)
			return httpx.Response(200, content=b"data: [DONE]\n")

		tools = ({"type": "function", "function": {"name": "t"}},)
		msgs = [
			ChatMessage("user", "q"),
			ChatMessage("assistant", "", (ToolCall("c1", "t", "{}"),)),
			ChatMessage("tool", "r", tool_call_id="c1"),
		]
		list(_client(handler).chat_stream(msgs, ChatOptions(10, 0.5, tools)))
		body = seen["body"]
		self.assertEqual(seen["path"], "/v1/chat/completions")
		self.assertEqual(seen["auth"], f"Bearer {KEY}")
		self.assertTrue(body["stream"])
		self.assertEqual(body["stream_options"], {"include_usage": True})
		self.assertEqual(body["tools"], list(tools))
		self.assertEqual([m["role"] for m in body["messages"]], ["user", "assistant", "tool"])
		self.assertEqual(body["messages"][1]["tool_calls"][0]["function"]["name"], "t")
		self.assertEqual(body["messages"][2]["tool_call_id"], "c1")

	def test_broken_json_line(self):
		h = lambda req: httpx.Response(200, content=b"data: {nope\n")  # noqa: E731
		with self.assertRaises(ProviderBadResponse):
			_stream(h)


class TestErrors(UnitTestCase):
	def _err(self, status, code="", headers=None):
		body = json.dumps({"error": {"code": code, "message": f"leak {KEY}"}}).encode()
		h = lambda req: httpx.Response(status, content=body, headers=headers or {})  # noqa: E731
		with patch("frappe.logger") as lg:
			try:
				_stream(h)
			except Exception as exc:
				self.assertNotIn(KEY, str(exc))
				self.assertNotIn(KEY, repr(exc.detail))
				self.assertNotIn(KEY, str(lg.mock_calls))
				return exc
		self.fail("no error")

	def test_status_mapping(self):
		self.assertIsInstance(self._err(401), ProviderAuthError)
		self.assertIsInstance(self._err(403), ProviderAuthError)
		self.assertIsInstance(self._err(429), ProviderRateLimit)
		self.assertIsInstance(self._err(503), ProviderRateLimit)
		self.assertIsInstance(self._err(529), ProviderRateLimit)
		self.assertEqual(self._err(500).detail, "http_5xx")
		self.assertEqual(self._err(404).detail, "http_4xx")

	def test_code_mapping(self):
		self.assertIsInstance(self._err(400, "context_length_exceeded"), ProviderContextLength)
		self.assertIsInstance(self._err(400, "string_above_max_length"), ProviderContextLength)
		self.assertIsInstance(self._err(400, "content_filter"), ProviderContentFilter)

	def test_redirect(self):
		exc = self._err(302)
		self.assertEqual(exc.detail, "redirect")

	def test_timeout_and_transport(self):
		def boom(exc):
			def h(req):
				raise exc

			return h

		with self.assertRaises(ProviderTimeout):
			_stream(boom(httpx.ReadTimeout("t")))
		with self.assertRaises(ProviderUnreachable):
			_stream(boom(httpx.ConnectError("c")))

	def test_key_not_in_repr(self):
		self.assertNotIn(KEY, repr(_config()))


class TestEmbed(UnitTestCase):
	def _body(self, vectors):
		return json.dumps({"data": [{"index": i, "embedding": v} for i, v in vectors]}).encode()

	def test_orders_by_index(self):
		body = self._body([(1, [3.0, 4.0]), (0, [1.0, 2.0])])
		c = _client(lambda req: httpx.Response(200, content=body))
		self.assertEqual(c.embed(["a", "b"]), [[1.0, 2.0], [3.0, 4.0]])

	def test_empty_makes_no_call(self):
		def h(req):
			raise AssertionError("called")

		self.assertEqual(_client(h).embed([]), [])

	def test_wrong_count_and_dimension(self):
		body = self._body([(0, [1.0])])
		with self.assertRaises(ProviderBadResponse):
			_client(lambda r: httpx.Response(200, content=body)).embed(["a", "b"])
		body = self._body([(0, [1.0]), (1, [1.0, 2.0])])
		with self.assertRaises(ProviderBadResponse):
			_client(lambda r: httpx.Response(200, content=body)).embed(["a", "b"])
		body = self._body([(0, [1.0, 2.0])])
		with self.assertRaises(ProviderBadResponse):
			_client(lambda r: httpx.Response(200, content=body), dimension=3).embed(["a"])

	def test_oversize(self):
		with patch.object(client_mod, "MAX_EMBED_BYTES", 10):
			body = self._body([(0, [1.0, 2.0, 3.0])])
			with self.assertRaises(ProviderBadResponse) as ctx:
				_client(lambda r: httpx.Response(200, content=body)).embed(["a"])
		self.assertEqual(ctx.exception.detail, "too_large")


class TestRetry(UnitTestCase):
	def _seq(self, statuses, headers=None):
		calls = []

		def h(req):
			calls.append(1)
			s = statuses[min(len(calls) - 1, len(statuses) - 1)]
			if s == 200:
				return httpx.Response(200, content=b"data: [DONE]\n")
			return httpx.Response(s, content=b"{}", headers=headers or {})

		return h, calls

	def test_retry_then_success(self):
		sleeps = []
		h, calls = self._seq([429, 200])
		_stream(h, sleep=sleeps.append)
		self.assertEqual((len(calls), sleeps), (2, [1.0]))

	def test_exhausted(self):
		sleeps = []
		h, calls = self._seq([429])
		with self.assertRaises(ProviderRateLimit):
			_stream(h, sleep=sleeps.append)
		self.assertEqual((len(calls), sleeps), (3, [1.0, 3.0]))

	def test_retry_after_honoured_and_capped(self):
		sleeps = []
		h, _ = self._seq([429, 200], {"retry-after": "3"})
		_stream(h, sleep=sleeps.append)
		self.assertEqual(sleeps, [3.0])
		sleeps.clear()
		h, calls = self._seq([429, 200], {"retry-after": "60"})
		with self.assertRaises(ProviderRateLimit):
			_stream(h, sleep=sleeps.append)
		self.assertEqual((len(calls), sleeps), (1, []))

	def test_no_retry_after_first_byte(self):
		calls = []

		class Broken(httpx.SyncByteStream):
			def __iter__(self):
				yield b'data: {"choices":[{"delta":{"content":"x"}}]}\n'
				raise httpx.ReadError("cut")

		def h(req):
			calls.append(1)
			return httpx.Response(200, stream=Broken())

		with self.assertRaises(ProviderUnreachable):
			_stream(h)
		self.assertEqual(len(calls), 1)


class TestCaps(UnitTestCase):
	def test_stream_cap(self):
		with patch.object(client_mod, "MAX_STREAM_BYTES", 50):
			with self.assertRaises(ProviderBadResponse) as ctx:
				_stream()
		self.assertEqual(ctx.exception.detail, "too_large")

	def test_error_body_cap(self):
		big = b"x" * (client_mod.read_capped.__defaults__[0] + 1)
		with self.assertRaises(ProviderBadResponse) as ctx:
			_stream(lambda r: httpx.Response(500, content=big))
		self.assertEqual(ctx.exception.detail, "too_large")

	def test_total_time(self):
		ticks = iter([0.0, 0.0, 1000.0, 2000.0, 3000.0, 4000.0, 5000.0, 6000.0, 7000.0])
		with self.assertRaises(ProviderTimeout):
			_stream(clock=lambda: next(ticks))

	def test_cancel_closes_response(self):
		token = CancelToken()
		closed = []
		real_close = httpx.Response.close

		def close(self):
			closed.append(1)
			real_close(self)

		c = _client(lambda r: httpx.Response(200, content=FIXTURE.read_bytes()), cancel=token)
		gen = c.chat_stream(MSGS, OPTS)
		next(gen)
		token.cancel()
		with patch.object(httpx.Response, "close", close), self.assertRaises(StoppedByUser):
			next(gen)
		self.assertTrue(closed)

	def test_cancel_token_poll(self):
		flag = {"v": False}
		token = CancelToken(poll=lambda: flag["v"])
		token.raise_if_cancelled()
		flag["v"] = True
		with self.assertRaises(StoppedByUser):
			token.raise_if_cancelled()


class TestMock(UnitTestCase):
	def test_fake_has_client_surface(self):
		for name in ("provider", "chat_stream", "embed", "close"):
			self.assertTrue(hasattr(FakeLLM, name), name)
			self.assertTrue(hasattr(LLMClient, name), name)

	def test_sse_lines_roundtrip(self):
		lines = sse_lines({"choices": [{"delta": {"content": "a"}}]})
		self.assertEqual(len(list(iter_sse(lines))), 1)
