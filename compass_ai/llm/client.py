"""Adapted from frappe/flow/harness (flow_harness/model/chat_completions.py), MIT licence.
Changes: async to sync, typed errors from compass_ai.exceptions.

OpenAI-compatible client. Every connection goes through `compass_ai.net`.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from urllib.parse import urlparse

import frappe
import httpx

from compass_ai.constants import (
	CONNECT_TIMEOUT_S,
	MAX_EMBED_BYTES,
	MAX_STREAM_BYTES,
	TOTAL_TIMEOUT_S,
)
from compass_ai.exceptions import ProviderBadResponse, ProviderTimeout, ProviderUnreachable
from compass_ai.llm import wire
from compass_ai.llm.cancel import CancelToken
from compass_ai.llm.retry import parse_retry_after, with_retries
from compass_ai.net import guard_response, iter_capped, read_capped, resolve_and_check, safe_client
from compass_ai.types import ChatMessage, ChatOptions, ProviderConfig, StreamEvent, ToolCall


def iter_sse(lines: Iterable[str]) -> Iterator[str]:
	"""Yield the payload of each `data:` line. `[DONE]` ends the stream, comments and `event:` are skipped."""
	for line in lines:
		if not line or line.startswith(":") or not line.startswith("data:"):
			continue
		data = line[5:].strip()
		if data == "[DONE]":
			return
		if data:
			yield data


class ToolCallAssembler:
	"""Folds the fragments of tool calls (split at arbitrary points) into whole calls."""

	def __init__(self) -> None:
		self._parts: dict[int, dict[str, str]] = {}

	def add(self, ev: StreamEvent) -> None:
		if ev.kind != "tool_call":
			return
		part = self._parts.setdefault(ev.call_index, {"id": "", "name": "", "arguments": ""})
		part["id"] = ev.call_id or part["id"]
		part["name"] = ev.call_name or part["name"]
		part["arguments"] += ev.text

	def calls(self) -> tuple[ToolCall, ...]:
		return tuple(
			ToolCall(p["id"] or f"call_{i}", p["name"], p["arguments"])
			for i, p in sorted(self._parts.items())
		)


class LLMClient:
	def __init__(
		self,
		config: ProviderConfig,
		http: httpx.Client,
		*,
		cancel: CancelToken | None = None,
		sleep: Callable[[float], None] = time.sleep,
		clock: Callable[[], float] = time.monotonic,
	) -> None:
		self._config = config
		self._http = http
		self._cancel = cancel
		self._sleep = sleep
		self._clock = clock

	@property
	def provider(self) -> str:
		return self._config.name

	def _request(self, path: str, body: dict, read_timeout: float) -> httpx.Request:
		headers = {"Content-Type": "application/json"}
		if self._config.api_key:
			headers["Authorization"] = f"Bearer {self._config.api_key}"
		full = urlparse(self._config.base_url).path.rstrip("/") + path
		timeout = httpx.Timeout(
			CONNECT_TIMEOUT_S, read=read_timeout, write=read_timeout, pool=CONNECT_TIMEOUT_S
		)
		return self._http.build_request("POST", full, json=body, headers=headers, timeout=timeout)

	def _send(self, request: httpx.Request, started: float) -> httpx.Response:
		response = with_retries(
			lambda: self._http.send(request, stream=True), sleep=self._sleep, cancel=self._cancel
		)
		try:
			guard_response(response)
			if response.status_code != 200:
				body = read_capped(response)
				retry_after = parse_retry_after(response.headers.get("retry-after"))
				raise wire.map_error(response.status_code, wire.error_code_of(body), retry_after)
		except Exception as exc:
			response.close()
			self._log(response.status_code, exc, started)
			raise
		return response

	def _log(self, status: int, exc: Exception | None, started: float) -> None:
		# provider, status, error class and duration only: never headers, bodies or prompts
		frappe.logger("compass_ai").info(
			"provider=%s status=%s error=%s ms=%d",
			self._config.name,
			status,
			type(exc).__name__ if exc else "-",
			(self._clock() - started) * 1000,
		)

	def chat_stream(self, messages: Sequence[ChatMessage], options: ChatOptions) -> Iterator[StreamEvent]:
		started = self._clock()
		body = wire.build_chat_payload(self._config.model, messages, options, self._config.redaction)
		response = self._send(self._request("/chat/completions", body, options.timeout_s), started)
		try:
			lines = iter_capped(response.iter_lines(), MAX_STREAM_BYTES)
			for data in iter_sse(lines):  # type: ignore[arg-type]
				if self._cancel:
					self._cancel.raise_if_cancelled()
				if self._clock() - started > TOTAL_TIMEOUT_S:
					raise ProviderTimeout("total")
				yield from wire.parse_chunk(data)
			self._log(200, None, started)
		except httpx.TimeoutException as exc:
			raise ProviderTimeout("timeout") from exc
		except httpx.TransportError as exc:
			raise ProviderUnreachable("transport") from exc
		finally:
			response.close()

	def embed(self, texts: Sequence[str]) -> list[list[float]]:
		if not texts:
			return []
		started = self._clock()
		body = wire.build_embed_payload(self._config.model, texts, self._config.redaction)
		response = self._send(self._request("/embeddings", body, 60), started)
		try:
			vectors = wire.parse_embeddings(read_capped(response, MAX_EMBED_BYTES), len(texts))
		except httpx.TimeoutException as exc:
			raise ProviderTimeout("timeout") from exc
		except httpx.TransportError as exc:
			raise ProviderUnreachable("transport") from exc
		finally:
			response.close()
		dim = self._config.dimension
		if dim and vectors and len(vectors[0]) != dim:
			raise ProviderBadResponse("bad_response")
		return vectors

	def close(self) -> None:
		self._http.close()


def connect(config: ProviderConfig, *, cancel: CancelToken | None = None) -> LLMClient:
	target = resolve_and_check(config.base_url, config.allow_private, config.approved_address)
	return LLMClient(config, safe_client(target), cancel=cancel)
