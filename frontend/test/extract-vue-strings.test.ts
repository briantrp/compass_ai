import { describe, expect, it } from "vitest"
import { extractStrings, findDynamicCalls } from "../../scripts/extract-vue-strings.mjs"

describe("extract-vue-strings", () => {
	it("finds literals in script and template", () => {
		const source = `const a = __("One")\n<p>{{ __('Two {0}', [x]) }}</p>\n__("Say \\"hi\\"")`
		const found = extractStrings(source, "f.vue")
		expect(found.map((f) => f.msgid)).toEqual(["One", "Two {0}", 'Say "hi"'])
		expect(found.map((f) => f.line)).toEqual([1, 2, 3])
	})
	it("reports dynamic calls but not definitions or methods", () => {
		const source = "function __(t) {}\nconst a = __(name)\nconst b = __(`x ${y}`)\nobj.__(z)\nconst c = __('ok')"
		const dynamic = findDynamicCalls(source, "f.ts")
		expect(dynamic.map((d) => d.line)).toEqual([2, 3])
	})
})
