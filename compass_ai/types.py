"""Shared contracts for every Compass module. Pure types: no Frappe import, testable without a site."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal, TypedDict

if TYPE_CHECKING:
	from compass_ai.tools.context import SourceRegistry

Slot = Literal["chat", "embedding"]
# derived state, mapping in design 5.1
RagState = Literal[
	"on", "off_ai", "off_no_vector", "off_stale_index", "reindexing", "off_no_embedding", "off_no_app"
]
# chat role, not a Frappe role
Role = Literal["system", "user", "assistant", "tool"]
Reason = Literal["done", "stopped", "step_limit", "tool_limit", "budget", "error"]
StreamKind = Literal["text", "reasoning", "tool_call", "usage", "finish"]


@dataclass(frozen=True, slots=True)
class RedactionOptions:
	"""The switchable kinds. Tokens, keys, passwords and AHV numbers are always redacted."""

	cards: bool = True
	ibans: bool = True


@dataclass(frozen=True, slots=True)
class ProviderConfig:
	name: str
	base_url: str
	model: str
	slot: Slot
	# repr=False: the key must never reach a log or an error message
	api_key: str = field(repr=False)
	allow_private: bool = False
	approved_address: str | None = None
	dimension: int | None = None
	redaction: RedactionOptions = RedactionOptions()


@dataclass(frozen=True, slots=True)
class ToolCall:
	id: str
	name: str
	arguments: str  # raw JSON from the model


@dataclass(frozen=True, slots=True)
class ChatMessage:
	role: Role
	content: str
	tool_calls: tuple[ToolCall, ...] = ()
	tool_call_id: str | None = None


@dataclass(frozen=True, slots=True)
class ChatOptions:
	max_tokens: int
	temperature: float
	tools: tuple[dict, ...] = ()
	timeout_s: int = 60


@dataclass(frozen=True, slots=True)
class StreamEvent:
	"""One delta. `tool_call` and `usage` carry their payload in the fields below `text`."""

	kind: StreamKind
	text: str = ""
	call_index: int = -1
	call_id: str = ""
	call_name: str = ""
	tokens_in: int = 0
	tokens_out: int = 0
	finish_reason: str = ""


@dataclass(frozen=True, slots=True)
class ToolSpec:
	name: str
	description: str
	parameters: dict
	handler: str  # dotted path, loaded lazily
	read_only: bool
	origin: Literal["compass", "hook"]
	app: str  # "compass", "manual" or the app name
	kind: Literal["tool", "skill"] = "tool"

	@property
	def key(self) -> str:
		return f"{self.kind}:{self.app}:{self.name}"


@dataclass(frozen=True, slots=True)
class SourceRef:
	doctype: str
	docname: str
	label: str
	n: int = 0  # assigned by SourceRegistry


@dataclass(frozen=True, slots=True)
class ToolResult:
	ok: bool
	data: dict | list | str | None = None
	error_code: str = ""
	truncated: bool = False
	sources: tuple[SourceRef, ...] = ()
	action: str = ""  # name of the Compass Action a write call created


class HandlerReturn(TypedDict, total=False):
	"""Return shape of every tool handler. `ok` is required, the registry checks type and keys."""

	ok: bool
	data: dict | list | str | None
	error_code: str
	sources: list[dict]


@dataclass(frozen=True, slots=True)
class ToolContext:
	user: str
	conversation: str
	message: str
	request_id: str
	blocks: frozenset[tuple[str, str]]  # blocked (doctype, fieldname), read once per turn
	sources: SourceRegistry  # numbers sources [n], at most 12
	agent_run: str = ""  # set when a scheduled agent makes the calls


ToolHandler = Callable[[ToolContext, dict], HandlerReturn]


@dataclass(frozen=True, slots=True)
class Chunk:
	name: str
	app: str
	doctype: str
	docname: str
	field: str
	content_hash: str
	content: str


@dataclass(frozen=True, slots=True)
class Hit:
	chunk: Chunk
	score: float
	source: SourceRef


@dataclass(frozen=True, slots=True)
class RetrievalResult:
	hits: tuple[Hit, ...]
	state: str  # "ok" or the reason


@dataclass(frozen=True, slots=True)
class AIState:
	kind: Literal["active", "off_disabled", "off_no_provider", "off_untested"]
	rag: RagState


@dataclass(frozen=True, slots=True)
class DailyLimit:
	used: int
	max: int
	resets_at: str  # ISO timestamp, midnight site time


@dataclass(frozen=True, slots=True)
class BootData:
	"""One type for the boot endpoint, the page boot and the desk boot (desk sets limit to None)."""

	access: dict[str, bool]
	ai_state: str
	rag: RagState
	can_chat: bool
	bubble_allowed: bool
	max_message_chars: int
	provider: dict[str, str] | None
	data_kinds: tuple[str, ...]
	summary_blocked_doctypes: tuple[str, ...]
	limit: DailyLimit | None
	# active chat providers the user may pick; today exactly the one of the settings
	chat_providers: tuple[dict[str, str], ...] = ()
	# Compass and its write switch are on: proposals can be approved
	writes_enabled: bool = False
