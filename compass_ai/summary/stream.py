"""Realtime stream of one summary (partial text while the model answers). Only to the requester.
The end event stays authoritative: the UI replaces the streamed text with it."""

from __future__ import annotations

import time
from collections.abc import Callable

import frappe
from frappe.realtime import get_user_room

from compass_ai.constants import SUMMARY_FLUSH_MS, SUMMARY_READ_CHECK_S

DELTA_EVENT = "compass_ai:summary_delta"


class SummaryStream:
	"""Collects text parts and sends them as throttled delta events. Reasoning never gets here.

	`may_read` is asked before the first delta and then at most every SUMMARY_READ_CHECK_S: when the
	access is gone it raises PermissionError, so no further text leaves the job."""

	def __init__(
		self,
		user: str,
		request_id: str,
		doctype: str,
		name: str,
		may_read: Callable[[], bool],
		*,
		clock: Callable[[], float] = time.monotonic,
		send: Callable[..., None] | None = None,
		event: str = DELTA_EVENT,
	) -> None:
		self._event = event
		self.user, self.request_id, self.doctype, self.name = user, request_id, doctype, name
		self._may_read, self._clock, self._send = may_read, clock, send
		self._seq = 0
		self._pending: list[str] = []
		self._last_send = clock()
		self._last_check: float | None = None

	def add(self, text: str) -> None:
		if not text:
			return
		self._pending.append(text)
		if self._clock() - self._last_send >= SUMMARY_FLUSH_MS / 1000:
			self.flush()

	def reset(self) -> None:
		"""A new model attempt starts: the UI drops what it has shown so far."""
		self._pending = []
		self._emit("", reset=True)

	def flush(self) -> None:
		if not self._pending:
			return
		self._check_read()
		text, self._pending = "".join(self._pending), []
		self._emit(text)

	def _check_read(self) -> None:
		now = self._clock()
		if self._last_check is not None and now - self._last_check < SUMMARY_READ_CHECK_S:
			return
		self._last_check = now
		if not self._may_read():
			self._pending = []
			raise frappe.PermissionError

	def _emit(self, text: str, *, reset: bool = False) -> None:
		payload = {
			"request_id": self.request_id,
			"doctype": self.doctype,
			"name": self.name,
			"seq": self._seq,
			"text": text,
		}
		if reset:
			payload["reset"] = True
		self._seq += 1
		self._last_send = self._clock()
		try:
			# no after_commit: the job holds no transaction, the text is not stored anywhere
			# looked up per call so a test or a patch of frappe.publish_realtime takes effect
			send = self._send or frappe.publish_realtime
			# the room is explicit: with `user` alone a task id of the caller would win over the user
			send(event=self._event, message=payload, room=get_user_room(self.user), user=self.user)
		except Exception:
			# never into the job: log the request id only
			frappe.logger("compass_ai").error("summary delta failed request_id=%s", self.request_id)
