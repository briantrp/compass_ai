"""Adapted from frappe/flow/harness (flow_harness/model/cancellation.py), MIT licence.
Changes: async to sync, typed errors from compass_ai.exceptions.
"""

from __future__ import annotations

from collections.abc import Callable

from compass_ai.exceptions import StoppedByUser


class CancelToken:
	"""Cooperative stop flag. `poll` lets the caller bridge a shared store such as the stop cache key."""

	def __init__(self, poll: Callable[[], bool] | None = None) -> None:
		self._poll = poll
		self._cancelled = False

	def cancel(self) -> None:
		self._cancelled = True

	@property
	def cancelled(self) -> bool:
		if not self._cancelled and self._poll is not None and self._poll():
			self._cancelled = True
		return self._cancelled

	def raise_if_cancelled(self) -> None:
		if self.cancelled:
			raise StoppedByUser
