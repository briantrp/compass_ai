"""Per-document summary job. Runs as the requester, reads only fields that user may read, answers by realtime."""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import frappe
from frappe import _
from frappe.realtime import get_user_room

from compass_ai import field_access, providers, usage
from compass_ai.app_access import app_records_allowed
from compass_ai.compass_ai.doctype.compass_settings.compass_settings import summary_doctype_problem
from compass_ai.constants import (
	RESULT_MAX_CHARS,
	SUMMARY_JOB_TIMEOUT_S,
	SUMMARY_MAX_INPUT_CHARS,
	SUMMARY_MAX_TOKENS,
)
from compass_ai.exceptions import (
	AIOff,
	BudgetExceeded,
	CompassError,
	ProviderBadResponse,
	ProviderError,
)
from compass_ai.guardrails import redact
from compass_ai.guardrails.stream import redact_events
from compass_ai.llm.client import connect
from compass_ai.llm.summary_prompt import summary_messages
from compass_ai.redaction_options import current_options
from compass_ai.summary.stream import SummaryStream
from compass_ai.types import ChatOptions, RedactionOptions

# DECISIONS 1: the child row field is `document_type`, `doctype` is a Frappe standard attribute
SUMMARY_ROW_FIELD = "document_type"
EVENT = "compass_ai:summary_done"


@dataclass(frozen=True, slots=True)
class SummaryInput:
	state: Literal["ok", "empty", "too_long"]
	text: str = ""


def build_input(fields: Sequence[tuple[str, str]], limit: int = SUMMARY_MAX_INPUT_CHARS) -> SummaryInput:
	lines = [f"{label}: {value}" for label, value in fields if value and value.strip()]
	text = "\n".join(lines)
	if not text.strip():
		return SummaryInput("empty")
	if len(text) > limit:
		return SummaryInput("too_long")  # no second pass, no map-reduce
	return SummaryInput("ok", text)


def may_read(doctype: str, name: str, user: str) -> bool:
	"""False also for a missing document, so the answer is no existence oracle."""
	try:
		return app_records_allowed(doctype) and bool(
			frappe.has_permission(doctype, "read", doc=name, user=user)
		)
	except frappe.DoesNotExistError:
		return False


def is_summary_enabled(doctype: str) -> bool:
	"""On for every regular DocType unless the admin blocked it (the table holds the blocked ones)."""
	if not frappe.db.exists("DocType", doctype):
		return False
	meta = frappe.get_meta(doctype)
	if summary_doctype_problem(doctype, True, bool(meta.istable), bool(meta.issingle)):
		return False
	if not app_records_allowed(doctype):
		return False
	settings = frappe.get_cached_doc("Compass Settings")
	return not any(row.get(SUMMARY_ROW_FIELD) == doctype for row in settings.get("summary_doctypes") or [])


def enqueue_summary(doctype: str, name: str, user: str) -> dict[str, str]:
	request_id = str(uuid.uuid4())
	# with a running job enqueue returns None: the client matches events by doctype and name (P27)
	frappe.enqueue(
		"compass_ai.summary.service.run",
		# own queue so a long index rebuild on "default" cannot hold a summary back
		queue="long",
		timeout=SUMMARY_JOB_TIMEOUT_S,
		job_id=f"compass_sum:{doctype}:{name}:{user}",
		deduplicate=True,
		doctype=doctype,
		name=name,
		user=user,
		request_id=request_id,
	)
	return {"status": "queued", "request_id": request_id}


def flatten(snap) -> list[tuple[str, str]]:
	pairs = [(f.label, f.value) for f in snap.fields]
	for table in snap.tables:
		for i, row in enumerate(table.rows, start=1):
			pairs.append((f"{table.label} {i}", "; ".join(f"{v.label}: {v.value}" for v in row)))
	return pairs


def with_redaction_note(text: str, found: set[str]) -> str:
	"""Tells the reader that the model did not see everything. Kinds and values are not named."""
	if not found:
		return text
	return f"{text}\n\n_{_('Some sensitive values were redacted before sending.')}_"


def _read_stream(
	client, messages, options, redaction: RedactionOptions, found: set[str], stream: SummaryStream | None
) -> tuple[str, int, int]:
	parts: list[str] = []
	tin = tout = 0
	for ev in redact_events(client.chat_stream(messages, options), redaction, found):
		if ev.kind == "text":  # reasoning events are skipped here, they never reach the UI
			parts.append(ev.text)
			if stream:
				stream.add(ev.text)
		elif ev.kind == "usage":
			tin, tout = ev.tokens_in, ev.tokens_out
	if stream:
		stream.flush()
	return "".join(parts), tin, tout


def _summarise(doctype: str, name: str, user: str, request_id: str = "") -> str:
	state = providers.ai_state()
	if state.kind != "active":
		raise AIOff(state.kind)
	usage.check_budget(user)
	if not may_read(doctype, name, user):
		raise frappe.PermissionError
	data = build_input(flatten(field_access.snapshot(doctype, name, user)))
	if data.state != "ok":
		raise CompassError(data.state)
	language = frappe.translate.get_user_lang(user)
	redaction = current_options()
	cleaned = redact(data.text, redaction)
	found = set(cleaned.kinds)
	messages = summary_messages(cleaned.text, doctype, secrets.token_hex(4), language)
	config = providers.client("chat")
	client = connect(config)
	options = ChatOptions(max_tokens=SUMMARY_MAX_TOKENS, temperature=0.2, tools=(), timeout_s=60)
	stream = SummaryStream(user, request_id, doctype, name, lambda: may_read(doctype, name, user))
	try:
		text, tin, tout = _read_stream(client, messages, options, redaction, found, stream)
		if not text.strip():
			# reasoning models can spend the whole token budget thinking: one more try is cheap
			stream.reset()
			text, tin2, tout2 = _read_stream(client, messages, options, redaction, found, stream)
			tin, tout = tin + tin2, tout + tout2
	except ProviderError:
		usage.count_error(config.name)
		raise
	finally:
		client.close()
	if not tin and not tout:
		tin = usage.estimate_tokens(sum(len(m.content) for m in messages))
		tout = usage.estimate_tokens(len(text))
	usage.record(user, config.name, tin, tout)  # also counts an empty answer
	if not text.strip():
		raise ProviderBadResponse("empty")
	return with_redaction_note(text.strip()[:RESULT_MAX_CHARS], found)


def error_kind(exc: Exception) -> str:
	if isinstance(exc, AIOff):
		return "ai_off"
	if isinstance(exc, BudgetExceeded):
		return "limit_reached"
	if isinstance(exc, ProviderError):
		return "provider_error"
	if isinstance(exc, CompassError) and exc.code in ("empty", "too_long"):
		return exc.code
	if isinstance(exc, frappe.PermissionError):
		return "not_permitted"
	# class name and traceback only, never document text or prompts
	frappe.logger("compass_ai").exception("summary failed: %s", type(exc).__name__)
	return "internal"


def run(doctype: str, name: str, user: str, request_id: str) -> None:
	if frappe.session.user != user:  # enqueue carried the user over, the job never switches user
		raise frappe.PermissionError
	frappe.set_user_lang(user)
	try:
		text = _summarise(doctype, name, user, request_id)
	except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
		raise  # Frappe retries the job
	except Exception as exc:
		publish_result(user, request_id, doctype, name, error_kind=error_kind(exc))
	else:
		publish_result(user, request_id, doctype, name, text=text)


def publish_result(
	user: str,
	request_id: str,
	doctype: str,
	name: str,
	*,
	text: str | None = None,
	error_kind: str | None = None,
	event: str = EVENT,
) -> None:
	if (text is None) == (error_kind is None):
		raise ValueError("exactly one of text and error_kind")
	try:
		if text is not None and not may_read(doctype, name, user):
			text, error_kind = None, "not_permitted"  # access may have gone while the model ran
		payload = {"request_id": request_id, "doctype": doctype, "name": name}
		if text is not None:
			payload |= {"status": "done", "text": text}
		else:
			payload |= {"status": "error", "error_kind": error_kind}
		# the room is explicit: with `user` alone a task id of the caller would win over the user
		frappe.publish_realtime(
			event=event, message=payload, room=get_user_room(user), user=user, after_commit=True
		)
	except Exception:
		# never into the job: log the request id only
		frappe.logger("compass_ai").error("summary publish failed request_id=%s", request_id)
