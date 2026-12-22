"""Read helper for the restrictions page. Rules themselves go through the normal document API."""

from __future__ import annotations

import frappe

from compass_ai.api.guards import require_role, require_session
from compass_ai.constants import ROLE_ADMIN

ROLES_MAX = 500


@frappe.whitelist(methods=["GET"])
def list_roles() -> dict[str, list[str]]:
	"""A Compass Admin without System Manager may not list `Role`, but has to pick one for a rule."""
	require_session()
	require_role(ROLE_ADMIN)
	# get_all: role names only, behind the role check above
	names = frappe.get_all(
		"Role",
		filters={"disabled": 0, "name": ("!=", "Guest")},
		pluck="name",
		order_by="name",
		limit=ROLES_MAX,
	)
	return {"items": names}
