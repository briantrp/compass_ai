"""Daily usage counters and the daily token budget. The table is the only source of truth, no Redis."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import frappe
from frappe.query_builder.functions import Sum
from frappe.utils import cint, flt, get_system_timezone, now, now_datetime, nowdate

from compass_ai.exceptions import BudgetExceeded
from compass_ai.types import DailyLimit

# Constant SQL text with named parameters. `name` is a hash of the key, so the same row always has the same
# name and the upsert is atomic. owner/modified_by are fixed so sum rows carry no user name.
_UPSERT = (
	"INSERT INTO `tabCompass Usage Day` (name, creation, modified, modified_by, owner, docstatus, idx, "
	"`date`, `user`, provider, tool, tokens_in, tokens_out, cost, errors) "
	"VALUES (%(name)s, %(now)s, %(now)s, 'Administrator', 'Administrator', 0, 0, %(day)s, %(user)s, "
	"%(provider)s, %(tool)s, %(tin)s, %(tout)s, %(cost)s, %(errors)s) "
	"ON DUPLICATE KEY UPDATE tokens_in = tokens_in + VALUES(tokens_in), "
	"tokens_out = tokens_out + VALUES(tokens_out), cost = cost + VALUES(cost), "
	"errors = errors + VALUES(errors), modified = VALUES(modified)"
)


def estimate_tokens(chars: int) -> int:
	"""`ceil(chars / 3)` without provider numbers. Negative input gives 0."""
	return max(-(-chars // 3), 0)


def compute_cost(tokens_in: int, tokens_out: int, price_in_per_1m: float, price_out_per_1m: float) -> float:
	return (max(tokens_in, 0) * price_in_per_1m + max(tokens_out, 0) * price_out_per_1m) / 1_000_000


def row_name(day: str, user: str, provider: str, tool: str) -> str:
	return hashlib.sha1(f"{day}|{user}|{provider}|{tool}".encode()).hexdigest()  # noqa: S324 - key, not security


def next_midnight_iso(now: datetime) -> str:
	"""ISO timestamp of the next midnight in the timezone `now` carries."""
	return (now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).isoformat()


def _cost_for(provider: str, tokens_in: int, tokens_out: int) -> float:
	# Prices are provider data. Unknown provider or no price fields: cost stays 0.
	if not provider or not frappe.db.table_exists("Compass Provider"):
		return 0.0
	prices = frappe.db.get_value(
		"Compass Provider", provider, ["price_in_per_1m", "price_out_per_1m"], as_dict=True
	)
	if not prices:
		return 0.0
	return compute_cost(tokens_in, tokens_out, flt(prices.price_in_per_1m), flt(prices.price_out_per_1m))


def _upsert(user: str, provider: str, tool: str, tin: int, tout: int, cost: float, errors: int) -> None:
	day = nowdate()  # site timezone, never date.today()
	frappe.db.sql(
		_UPSERT,
		{
			"name": row_name(day, user, provider, tool),
			"now": now(),
			"day": day,
			"user": user,
			"provider": provider,
			"tool": tool,
			"tin": max(tin, 0),
			"tout": max(tout, 0),
			"cost": cost,
			"errors": errors,
		},
	)


def record(user: str, provider: str, tokens_in: int, tokens_out: int) -> None:
	"""Count tokens for the user row and the sum row (`user == ''`: sum row only)."""
	cost = _cost_for(provider, tokens_in, tokens_out)
	if user:
		_upsert(user, provider, "", tokens_in, tokens_out, cost, 0)
	_upsert("", provider, "", tokens_in, tokens_out, cost, 0)


def count_error(provider: str) -> None:
	# Must not run inside frappe.db.read_only(): the caller counts after the block.
	_upsert("", provider, "", 0, 0, 0.0, 1)


def count_tool_error(tool: str) -> None:
	_upsert("", "", tool, 0, 0, 0.0, 1)  # tool errors never go into the provider column


def used_today(user: str) -> int:
	ud = frappe.qb.DocType("Compass Usage Day")
	query = (
		frappe.qb.from_(ud)
		.select(Sum(ud.tokens_in + ud.tokens_out))
		.where((ud.date == nowdate()) & (ud.user == user))
	)
	return cint(query.run()[0][0] or 0)


def _limit() -> int:
	# Read on every check so a changed limit applies at once. 0 or empty means unlimited.
	return cint(frappe.db.get_single_value("Compass Settings", "daily_token_limit"))


def check_budget(user: str) -> None:
	limit = _limit()
	if limit > 0 and used_today(user) >= limit:
		raise BudgetExceeded


def daily_limit(user: str) -> DailyLimit | None:
	limit = _limit()
	if limit <= 0:
		return None
	local_now = now_datetime().replace(tzinfo=ZoneInfo(get_system_timezone()))
	return DailyLimit(used_today(user), limit, next_midnight_iso(local_now))
