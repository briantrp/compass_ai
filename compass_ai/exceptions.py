"""Typed Compass failures. Messages shown to users never contain provider text, keys or prompts."""

from __future__ import annotations

from frappe import _


class CompassError(Exception):
	"""Base of every typed Compass failure. `code` is the machine readable kind, `detail` is internal."""

	def __init__(self, code: str, detail: str = "") -> None:
		super().__init__(code)  # str(exc) is the code, never provider text
		self.code = code
		self.detail = detail  # for logs only: never a provider answer, key or prompt


class AIOff(CompassError):
	def __init__(self, reason: str) -> None:
		super().__init__("ai_off", reason)
		self.reason = reason


class BudgetExceeded(CompassError):
	def __init__(self) -> None:
		super().__init__("budget")


class StoppedByUser(CompassError):
	def __init__(self) -> None:
		super().__init__("stopped")


class ContextLost(CompassError):
	def __init__(self) -> None:
		super().__init__("context_lost")


class ProviderError(CompassError):
	KIND = "bad_response"

	def __init__(self, detail: str = "", *, kind: str | None = None) -> None:
		self.kind = kind or self.KIND
		super().__init__(self.kind, detail)


class ProviderAuthError(ProviderError):
	KIND = "auth"


class ProviderTimeout(ProviderError):
	KIND = "timeout"


class ProviderRateLimit(ProviderError):
	KIND = "rate_limit"


class ProviderContextLength(ProviderError):
	KIND = "context_length"


class ProviderContentFilter(ProviderError):
	KIND = "content_filter"


class ProviderUnreachable(ProviderError):
	KIND = "unreachable"


class ProviderBadResponse(ProviderError):
	KIND = "bad_response"


class EgressBlocked(ProviderError):
	"""`detail` is `scheme`, `address` or `dns`."""

	KIND = "egress_blocked"

	@property
	def reason(self) -> str:
		return self.detail


def user_message(error_kind: str, **values: str) -> str:
	"""Translated text for an error kind. Built per call because `_()` depends on the request language."""
	unreachable = _("The AI provider could not be reached.")
	texts = {
		"auth": _("The AI provider rejected the credentials. Ask a Compass admin to check the provider."),
		"timeout": _("The AI provider did not answer in time. Try again."),
		"rate_limit": _("The AI provider is busy. Try again in a moment."),
		"context_length": _("The conversation is too long for the model. Start a new conversation."),
		"content_filter": _("The AI provider declined to answer this request."),
		"unreachable": unreachable,
		"bad_response": unreachable,
		"egress_blocked": _("The provider address is not allowed. A Compass admin must approve it."),
		"budget": _("Your daily AI limit is reached. It resets tomorrow."),
		"ai_off": _("AI is off: {reason}.").format(reason=values.get("reason", "")),
		"interrupted": _("The answer was interrupted. Try again."),
	}
	if error_kind in texts:
		return texts[error_kind]
	return _("Something went wrong. Error id: {id}.").format(id=values.get("id", ""))


class RagStoreError(CompassError):
	"""Vector store SQL failed. The MySQL text goes to the log only, never into this message."""

	def __init__(self) -> None:
		super().__init__("rag_store")
