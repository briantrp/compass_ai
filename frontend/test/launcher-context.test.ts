import { describe, expect, it } from "vitest"
import { launcher } from "./launcher-module"

describe("sanitizeContext", () => {
	it("accepts plain strings within the limits", () => {
		expect(launcher.sanitizeContext({ doctype: "Sales Order", name: "SO-1" })).toEqual({
			doctype: "Sales Order",
			name: "SO-1",
		})
	})
	it("drops non strings and other shapes", () => {
		expect(launcher.sanitizeContext({ doctype: 1, name: "x" })).toBeNull()
		expect(launcher.sanitizeContext({ doctype: "A", name: { a: 1 } })).toBeNull()
		expect(launcher.sanitizeContext(null)).toBeNull()
		expect(launcher.sanitizeContext("A")).toBeNull()
		expect(launcher.sanitizeContext({ doctype: "A" })).toBeNull()
	})
	it("drops, not trims, too long values", () => {
		expect(launcher.sanitizeContext({ doctype: "d".repeat(140), name: "n".repeat(255) })).not.toBeNull()
		expect(launcher.sanitizeContext({ doctype: "d".repeat(141), name: "n" })).toBeNull()
		expect(launcher.sanitizeContext({ doctype: "d", name: "n".repeat(256) })).toBeNull()
	})
})

describe("contextFromRoute", () => {
	it("takes the document of a form route", () => {
		expect(launcher.contextFromRoute(["Form", "Quotation", "SAL-QTN-2026-00001"])).toEqual({
			doctype: "Quotation",
			name: "SAL-QTN-2026-00001",
		})
	})
	it("gives no context for lists, workspaces, single DocTypes, new and Compass records", () => {
		expect(launcher.contextFromRoute(["List", "Quotation", "List"])).toBeNull()
		expect(launcher.contextFromRoute(["Workspaces", "Selling"])).toBeNull()
		expect(launcher.contextFromRoute(["Form", "System Settings"])).toBeNull()
		expect(launcher.contextFromRoute(["Form", "Quotation", "new-quotation-abc"])).toBeNull()
		expect(launcher.contextFromRoute(["Form", "Compass Provider", "X"])).toBeNull()
		expect(launcher.contextFromRoute(undefined)).toBeNull()
	})
})
