"""Whether a user may (still) own a running agent, and stopping an agent that may not."""

from __future__ import annotations

import frappe

from compass_ai.agents import common
from compass_ai.audit import emit_audit
from compass_ai.constants import ROLE_AGENT_BUILDER, ROLE_USER

OWNER_DISABLED = "owner_disabled"
ROLE_LOST = "role_lost"


def stop_reason(user: str) -> str:
	"""Empty string: the user may run agents. Roles are read from Has Role, never from get_roles."""
	if not frappe.db.get_value("User", user, "enabled"):
		return OWNER_DISABLED
	for role in (ROLE_USER, ROLE_AGENT_BUILDER):
		if not frappe.db.exists("Has Role", {"parent": user, "parenttype": "User", "role": role}):
			return ROLE_LOST
	return ""


def stop_agent(agent: str, reason: str) -> None:
	"""Switch the agent off. Without the controller: its owner check is for people, not for this job."""
	frappe.db.set_value(common.AGENT, agent, {"enabled": 0, "stopped_reason": reason})
	emit_audit(common.AGENT_STOPPED, common.AGENT, agent, {"reason": reason})
