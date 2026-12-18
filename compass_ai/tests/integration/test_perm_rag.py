"""P30: retrieval and the index for two users over the six cases (PERM-03, PERM-07, AI-08, AI-10)."""

from __future__ import annotations

import json
from unittest import SkipTest
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.rag import retriever, store
from compass_ai.tests import perm_support as ps
from compass_ai.tools import registry
from compass_ai.tools.context import new_tool_context
from compass_ai.types import AIState

RAG_ON = AIState("active", "on")
FORBIDDEN_COLUMNS = ("owner", "user", "role", "owner_hint")


class TestPermRag(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not store.vector_available(force=True):
			raise SkipTest("VECTOR fehlt")
		cls.actors = ps.make_actors()
		ps.make_probe_doctype()
		cls.docs = ps.make_probe_docs()
		ps.make_chunk_table()  # DDL ends the transaction: setUpClass only, dedicated test site

	@classmethod
	def tearDownClass(cls):
		frappe.db.sql_ddl("DROP TABLE IF EXISTS compass_chunk")
		frappe.db.delete("Compass Index State", {"document_type": ps.PROBE})
		ps.drop_probe()
		super().tearDownClass()

	def setUp(self):
		frappe.db.rollback()
		self.enterContext(ps.rag_environment())
		self.enterContext(patch("compass_ai.providers.ai_state", return_value=RAG_ON))
		ps.seed_chunks(self.docs)

	def hits(self, user: str, **kwargs):
		with ps.as_user(user):
			return retriever.retrieve("alpha", user, **kwargs)

	def names(self, user: str) -> set[str]:
		result = self.hits(user)
		self.assertEqual(result.state, "ok")
		for hit in result.hits:
			for text in (*ps.SECRET_VALUES, *ps.RESTRICTED_VALUES):
				self.assertNotIn(text, hit.chunk.content)
		return {h.chunk.docname for h in result.hits}

	def test_retrieve_five_cases_and_revocation(self):  # T-PERM-07-1
		for case in ps.CASES:
			with self.subTest(case=case):
				setup = ps.prepare_case(case, self.actors, self.docs)
				found = self.names(setup.user)
				self.assertEqual(setup.name in found, ps.expected_readable(setup))
				if setup.revoke:
					setup.revoke()
					self.assertEqual(self.names(setup.user), set())

	def test_user_permission_hides_other_region(self):
		ps.prepare_case("user_permission", self.actors, self.docs)
		self.assertEqual(self.names(self.actors.b), {self.docs.de})

	def test_app_switched_off_and_block_list(self):  # T-PERM-07-1
		a = self.actors.a
		ps.prepare_case("baseline", self.actors, self.docs)
		self.assertEqual(self.names(a), {self.docs.ch, self.docs.de})
		with patch("compass_ai.providers.rag_apps", return_value=frozenset()):
			self.assertEqual(self.hits(a).hits, ())  # before any cleanup job ran
		with ps.settings_override(field_blocks=[{"document_type": ps.PROBE, "fieldname": "body"}]):
			fields = {h.chunk.field for h in self.hits(a).hits}
		self.assertEqual(fields, {"title"})

	def test_filtered_hits_leave_no_trace(self):  # T-AI-08-1
		ps.prepare_case("no_role", self.actors, self.docs)
		c = self.actors.c
		denied = self.hits(c)
		nothing = self.hits(c, doctype="No Such DocType")
		self.assertEqual((denied.hits, denied.state), (nothing.hits, nothing.state))
		self.assertEqual(denied.state, "ok")
		results = []
		for kwargs in ({}, {"doctype": "No Such DocType"}):
			with ps.as_user(c):
				ctx = new_tool_context(c, "c", "m", frozenset())
				res = registry.call("search_knowledge", json.dumps({"query": "alpha", **kwargs}), ctx)
			results.append((res.ok, res.data, res.error_code, res.sources))
		self.assertEqual(results[0], results[1])
		self.assertEqual(results[0][1], {"hits": [], "state": "ok"})  # no score, no count

	def test_chunk_has_no_secret(self):  # T-AI-10-1
		rows = frappe.db.sql("SELECT field, content FROM compass_chunk WHERE doctype = %s", ps.PROBE)
		self.assertTrue(rows)
		self.assertEqual({r[0] for r in rows}, {"title", "body"})
		for _field, content in rows:
			for text in (*ps.SECRET_VALUES, *ps.RESTRICTED_VALUES):
				self.assertNotIn(text, content)

	def test_index_carries_no_rights(self):  # T-PERM-07-4
		columns = {r[0] for r in frappe.db.sql("SHOW COLUMNS FROM compass_chunk")}
		self.assertFalse(columns & set(FORBIDDEN_COLUMNS), columns)
