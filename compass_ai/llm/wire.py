"""Pure wire functions for OpenAI-compatible APIs: payloads, chunks, error mapping. No Frappe, no network."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

from compass_ai.exceptions import (
	ProviderAuthError,
	ProviderBadResponse,
	ProviderContentFilter,
	ProviderContextLength,
	ProviderError,
	ProviderRateLimit,
)
from compass_ai.guardrails import redact_data, redact_messages
from compass_ai.types import ChatMessage, ChatOptions, RedactionOptions, StreamEvent

_CONTEXT_CODES = frozenset({"context_length_exceeded", "string_above_max_length"})


def build_chat_payload(
	model: str,
	messages: Sequence[ChatMessage],
	options: ChatOptions,
	redaction: RedactionOptions | None = None,
) -> dict:
	# last gate: whatever a caller assembled, nothing leaves unredacted
	messages, _kinds = redact_messages(messages, redaction)
	payload: dict = {
		"model": model,
		"messages": _merge_system([_message(m) for m in messages]),
		"stream": True,
		# not every gateway knows this key, those that do not ignore it
		"stream_options": {"include_usage": True},
		"max_tokens": options.max_tokens,
		"temperature": options.temperature,
	}
	if options.tools:
		payload["tools"] = redact_data(options.tools, redaction)
	return payload


def _merge_system(messages: list[dict]) -> list[dict]:
	"""Qwen and several other chat templates reject a second system message, so join them in order."""
	out: list[dict] = []
	for m in messages:
		if out and m["role"] == "system" and out[-1]["role"] == "system":
			out[-1] = {**out[-1], "content": f"{out[-1]['content']}\n\n{m['content']}"}
		else:
			out.append(m)
	return out


def _message(m: ChatMessage) -> dict:
	out: dict = {"role": m.role, "content": m.content}
	if m.tool_calls:
		out["content"] = m.content or None
		out["tool_calls"] = [
			{"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
			for c in m.tool_calls
		]
	if m.tool_call_id:
		out["tool_call_id"] = m.tool_call_id
	return out


def build_embed_payload(model: str, texts: Sequence[str], redaction: RedactionOptions | None = None) -> dict:
	return {"model": model, "input": redact_data(list(texts), redaction)}


def _reasoning_text(delta: Mapping) -> str:
	# The field name differs by provider: DeepSeek sends `reasoning_content`, OpenRouter sends `reasoning`.
	text = delta.get("reasoning_content") or delta.get("reasoning")
	return text if isinstance(text, str) else ""


def parse_chunk(data: str) -> list[StreamEvent]:
	try:
		chunk = json.loads(data)
	except ValueError as exc:
		raise ProviderBadResponse("bad_response") from exc
	if not isinstance(chunk, dict):
		raise ProviderBadResponse("bad_response")
	events: list[StreamEvent] = []
	choices = chunk.get("choices")
	if isinstance(choices, list) and choices and isinstance(choices[0], dict):
		delta = choices[0].get("delta") or {}
		if not isinstance(delta, dict):
			raise ProviderBadResponse("bad_response")
		if reasoning := _reasoning_text(delta):
			events.append(StreamEvent("reasoning", text=reasoning))
		if isinstance(delta.get("content"), str) and delta["content"]:
			events.append(StreamEvent("text", text=delta["content"]))
		for frag in delta.get("tool_calls") or []:
			fn = frag.get("function") or {}
			events.append(
				StreamEvent(
					"tool_call",
					text=fn.get("arguments") or "",
					call_index=int(frag.get("index") or 0),
					call_id=frag.get("id") or "",
					call_name=fn.get("name") or "",
				)
			)
		if choices[0].get("finish_reason"):
			events.append(StreamEvent("finish", finish_reason=str(choices[0]["finish_reason"])))
	usage = chunk.get("usage")
	if isinstance(usage, dict):
		events.append(
			StreamEvent(
				"usage",
				tokens_in=int(usage.get("prompt_tokens") or 0),
				tokens_out=int(usage.get("completion_tokens") or 0),
			)
		)
	return events


def parse_embeddings(body: bytes, expected: int) -> list[list[float]]:
	try:
		rows = json.loads(body)["data"]
		rows = sorted(rows, key=lambda r: r["index"])
		vectors = [[float(x) for x in r["embedding"]] for r in rows]
	except (ValueError, KeyError, TypeError) as exc:
		raise ProviderBadResponse("bad_response") from exc
	if len(vectors) != expected:
		raise ProviderBadResponse("bad_response")
	if vectors and (not vectors[0] or any(len(v) != len(vectors[0]) for v in vectors)):
		raise ProviderBadResponse("bad_response")
	return vectors


def error_code_of(body: bytes) -> str:
	"""Only the machine code of an error body. The human text of the provider is never read."""
	try:
		error = json.loads(body).get("error")
	except (ValueError, AttributeError):
		return ""
	if not isinstance(error, dict):
		return ""
	code = error.get("code") or error.get("type") or ""
	return code if isinstance(code, str) else ""


def map_error(status: int, code: str, retry_after: float | None) -> ProviderError:
	if code in _CONTEXT_CODES:
		return ProviderContextLength(f"http_{status}")
	if code == "content_filter":
		return ProviderContentFilter(f"http_{status}")
	if status in (401, 403):
		return ProviderAuthError(f"http_{status}")
	if status in (429, 503, 529):
		return ProviderRateLimit(f"http_{status}" + (f" retry_after={retry_after}" if retry_after else ""))
	if status >= 500:
		return ProviderBadResponse("http_5xx")
	return ProviderBadResponse("http_4xx")
