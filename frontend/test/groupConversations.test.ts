import { describe, expect, it } from "vitest"
import type { ConversationItem } from "@/types/chat"
import { groupConversations, groupKeyFor } from "@/utils/groupConversations"

const now = new Date(2026, 11, 18, 15, 0, 0)
const item = (name: string, at: string): ConversationItem => ({
	name,
	title: name,
	last_message_at: at,
	context_doctype: null,
	context_name: null,
	context_accessible: true,
})

describe("groupConversations", () => {
	it("sorts into today, yesterday, last 7 days and older, keeping the order", () => {
		const groups = groupConversations(
			[
				item("a", "2026-12-18 09:00:00.123"),
				item("b", "2026-12-18T01:00:00"),
				item("c", "2026-12-17 23:59:00"),
				item("d", "2026-12-12 10:00:00"),
				item("e", "2026-12-10 10:00:00"),
			],
			now,
		)
		expect(groups.map((g) => g.key)).toEqual(["today", "yesterday", "week", "older"])
		expect(groups[0]!.items.map((i) => i.name)).toEqual(["a", "b"])
		expect(groups[3]!.items.map((i) => i.name)).toEqual(["e"])
	})
	it("drops empty groups and puts unparsable dates into older", () => {
		expect(groupConversations([], now)).toEqual([])
		expect(groupKeyFor("garbage", now)).toBe("older")
		expect(groupConversations([item("a", "2026-12-18 09:00:00")], now).map((g) => g.key)).toEqual(["today"])
	})
})
