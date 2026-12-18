import { mount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"
import ProviderPicker from "@/chat/components/ProviderPicker.vue"
import { parseBootData } from "@/boot"
import { validBoot } from "./fixtures"

const one = [{ name: "P1", label: "Infomaniak", model: "Qwen3" }]

describe("ProviderPicker", () => {
	it("is a plain label with the provider name, no chevron, when there is one provider", () => {
		const wrapper = mount(ProviderPicker, { props: { providers: one } })
		expect(wrapper.text()).toBe("Infomaniak")
		expect(wrapper.find("svg").exists()).toBe(false)
		expect(wrapper.find("button").exists()).toBe(false)
		expect(wrapper.find("img").exists()).toBe(false)
	})
	it("opens as a model selector with several providers", () => {
		const wrapper = mount(ProviderPicker, { props: { providers: [...one, { name: "P2", label: "Other", model: "Llama" }] } })
		expect(wrapper.find("button").text()).toContain("Infomaniak")
		expect(wrapper.find("button svg").exists()).toBe(true)
	})
	it("renders nothing without a provider", () => {
		expect(mount(ProviderPicker, { props: { providers: [] } }).html()).toBe("<!--v-if-->")
	})
})

describe("boot chat_providers", () => {
	it("is read from the boot and defaults to an empty list", () => {
		expect(parseBootData({ ...validBoot, chat_providers: one })?.chat_providers).toEqual(one)
		const old: Record<string, unknown> = { ...validBoot }
		delete old.chat_providers
		expect(parseBootData(old)?.chat_providers).toEqual([])
	})
})
