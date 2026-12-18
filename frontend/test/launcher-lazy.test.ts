import { readFileSync } from "node:fs"
import path from "node:path"
import { gzipSync } from "node:zlib"
import { describe, expect, it } from "vitest"

const file = path.resolve(import.meta.dirname, "../../compass_ai/public/js/compass_launcher.bundle.js")
const source = readFileSync(file, "utf8")

describe("launcher source", () => {
	it("loads the panel by dynamic import only", () => {
		expect(source).toMatch(/import\(\/\* @vite-ignore \*\/ assets\.bubble_js\)/)
		expect(source).not.toMatch(/^import .* from/m)
	})
	it("stays under 10 kB gzip", () => {
		expect(gzipSync(source).length).toBeLessThan(10240)
	})
	it("has no colour literal, no own server call, and uses inert", () => {
		expect(source).not.toMatch(/#[0-9a-fA-F]{6}/)
		expect(source).not.toMatch(/frappe\.call/)
		expect(source).toContain("inert")
	})
})
