from __future__ import annotations

import re

import frappe
from frappe import _
from frappe.model.document import Document

from compass_ai.skills.limits import DESCRIPTION_MAX_CHARS, INSTRUCTIONS_MAX_CHARS, SKILL_NAME_RE


class CompassSkill(Document):
	def validate(self) -> None:
		if not re.fullmatch(SKILL_NAME_RE, self.skill_name or ""):
			frappe.throw(
				_(
					"The skill name may only contain lowercase letters, digits, hyphen and underscore "
					"(1 to 60 characters)."
				)
			)
		self.description = " ".join((self.description or "").split())
		if len(self.description) > DESCRIPTION_MAX_CHARS:
			frappe.throw(_("The description may have at most {0} characters.").format(DESCRIPTION_MAX_CHARS))
		if len(self.instructions or "") > INSTRUCTIONS_MAX_CHARS:
			frappe.throw(
				_("The instructions may have at most {0} characters.").format(INSTRUCTIONS_MAX_CHARS)
			)
		# never hook: hook skills come from files, not from this DocType
		self.origin = "manual"
