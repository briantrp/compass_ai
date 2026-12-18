import { describe, expect, it } from "vitest"
import { normalizeAddress } from "@/utils/address"
import { originOf, removeRow, toolKey, upsertRow } from "@/utils/rows"
import { reindexSignature } from "@/utils/signature"

describe("normalizeAddress", () => {
	it("adds the explicit default port and lower-cases the host", () => {
		expect(normalizeAddress("https://LLM.Example.com/v1")).toBe("llm.example.com:443")
		expect(normalizeAddress("http://10.0.0.5/x")).toBe("10.0.0.5:80")
		expect(normalizeAddress("http://localhost:11434")).toBe("localhost:11434")
	})
	it("returns null for invalid input", () => {
		expect(normalizeAddress("not a url")).toBeNull()
		expect(normalizeAddress("ftp://x.example")).toBeNull()
	})
})

describe("reindexSignature", () => {
	it("joins provider, model and dimension", () => {
		expect(reindexSignature("emb", "m", 1536)).toBe("emb|m|1536")
	})
	it("is null without a dimension", () => {
		expect(reindexSignature("emb", "m", null)).toBeNull()
		expect(reindexSignature("emb", "m", 0)).toBeNull()
	})
})

describe("rows", () => {
	it("upserts and removes by key", () => {
		const a = [{ key: "a", v: 1 }]
		expect(upsertRow(a, { key: "a", v: 2 })).toEqual([{ key: "a", v: 2 }])
		expect(upsertRow(a, { key: "b", v: 3 })).toHaveLength(2)
		expect(removeRow(a, "a")).toEqual([])
	})
	it("builds and parses tool keys", () => {
		expect(toolKey("tool", "compass", "search")).toBe("tool:compass:search")
		expect(originOf("skill:app_x:my:skill")).toEqual({ kind: "skill", app: "app_x", name: "my:skill" })
		expect(originOf("broken")).toBeNull()
	})
})
