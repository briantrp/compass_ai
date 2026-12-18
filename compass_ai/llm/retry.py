"""Adapted from frappe/flow/harness (flow_harness/model/retry.py), MIT licence.
Changes: async to sync, typed errors from compass_ai.exceptions.

Retries happen only until the response head arrives. Once a stream has started, nothing is repeated.
"""

from __future__ import annotations

import time
from collections.abc import Callable

import httpx

from compass_ai.constants import RETRIES
from compass_ai.exceptions import ProviderTimeout, ProviderUnreachable
from compass_ai.llm.cancel import CancelToken
from compass_ai.llm.wire import map_error

RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504, 529})
RETRY_BACKOFF_S = (1.0, 3.0)
RETRY_AFTER_MAX_S = 10.0


def parse_retry_after(value: str | None) -> float | None:
	"""Seconds from a `Retry-After` header. HTTP dates are ignored: providers send seconds."""
	if not value:
		return None
	try:
		seconds = float(value.strip())
	except ValueError:
		return None
	return seconds if seconds >= 0 else None


def with_retries(
	send: Callable[[], httpx.Response],
	*,
	retries: int = RETRIES,
	sleep: Callable[[float], None] = time.sleep,
	cancel: CancelToken | None = None,
) -> httpx.Response:
	"""Return the first non-retryable response, or the last one when retries run out (caller maps it)."""
	attempt = 0
	while True:
		if cancel:
			cancel.raise_if_cancelled()
		try:
			response = send()
		except httpx.TimeoutException as exc:
			if attempt >= retries:
				raise ProviderTimeout("timeout") from exc
			wait = RETRY_BACKOFF_S[min(attempt, len(RETRY_BACKOFF_S) - 1)]
		except httpx.TransportError as exc:
			raise ProviderUnreachable("transport") from exc
		else:
			if response.status_code not in RETRYABLE_STATUS or attempt >= retries:
				return response
			after = parse_retry_after(response.headers.get("retry-after"))
			response.close()  # the repeated request must not leave this one open
			if after is not None and after > RETRY_AFTER_MAX_S:
				# the provider asks for a longer pause than a chat turn can wait
				raise map_error(response.status_code, "", after)
			wait = after if after is not None else RETRY_BACKOFF_S[min(attempt, len(RETRY_BACKOFF_S) - 1)]
		attempt += 1
		sleep(wait)
