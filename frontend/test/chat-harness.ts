import { mount, flushPromises } from "@vue/test-utils"
import { createPinia, setActivePinia } from "pinia"
import { ref } from "vue"
import { createMemoryHistory, createRouter } from "vue-router"
import { vi } from "vitest"
import type { RealtimeConnection } from "@/api/realtime"
import { setRealtime } from "@/api/transport"
import { BOOT_KEY } from "@/composables/useBoot"
import type { BootData } from "@/types/boot"
import type { MessageItem } from "@/types/chat"
import ChatPage from "@/chat/views/ChatPage.vue"
import { renderMarkdown } from "@/utils/markdown"

export const bootData = (over: Partial<BootData> = {}): BootData => ({
	access: { user: true, admin: false, builder: false },
	ai_state: "active",
	rag: "on",
	can_chat: true,
	bubble_allowed: true,
	max_message_chars: 4000,
	provider: { label: "Acme AI", model: "m", host: "api.acme.test" },
	data_kinds: ["messages"],
	summary_blocked_doctypes: [],
	limit: null,
	chat_providers: [],
	writes_enabled: true,
	...over,
})

export function fakeRealtime() {
	const handlers = new Map<string, Set<(payload: unknown) => void>>()
	const reconnects = new Set<() => void>()
	const connection: RealtimeConnection = {
		subscribe(event, handler) {
			const set = handlers.get(event) ?? new Set()
			set.add(handler)
			handlers.set(event, set)
			return () => set.delete(handler)
		},
		onReconnect(handler) {
			reconnects.add(handler)
			return () => reconnects.delete(handler)
		},
		close: () => undefined,
	}
	return {
		connection,
		emit: (payload: Record<string, unknown>) => handlers.get("compass_chat")?.forEach((h) => h(payload)),
		reconnect: () => reconnects.forEach((h) => h()),
	}
}

export const settle = async (ms = 40) => {
	await new Promise((resolve) => setTimeout(resolve, ms))
	await flushPromises()
}

export const ev = (seq: number, rest: Record<string, unknown>) => ({ conversation: "c1", message: "a1", seq, ...rest })

export interface ApiMock {
	sendMessage: ReturnType<typeof vi.fn>
	stopMessage: ReturnType<typeof vi.fn>
	listConversations: ReturnType<typeof vi.fn>
	getMessages: ReturnType<typeof vi.fn>
	deleteConversation: ReturnType<typeof vi.fn>
}

/** `stored` is the server state, newest first like API-04. */
export const server = { stored: [] as MessageItem[] }

export function wire(apiMock: ApiMock): void {
	server.stored = []
	apiMock.listConversations.mockResolvedValue({ ok: true, data: { items: [], start: 0, page_length: 20, has_more: false } })
	apiMock.getMessages.mockImplementation(async () => ({
		ok: true,
		data: { items: [...server.stored], start: 0, page_length: 50, has_more: false },
	}))
	apiMock.stopMessage.mockResolvedValue({ ok: true, data: { status: "stopping" } })
}

export async function mountChat(boot: BootData = bootData(), path = "/chat") {
	// marked and dompurify are lazy imports: loading them can take longer than settle() on a busy machine
	await renderMarkdown("", [])
	setActivePinia(createPinia())
	const rt = fakeRealtime()
	setRealtime(rt.connection)
	const router = createRouter({
		history: createMemoryHistory(),
		routes: [{ path: "/chat/:conversation?", component: ChatPage }],
	})
	await router.push(path)
	const wrapper = mount(ChatPage, {
		global: {
			plugins: [router],
			provide: { [BOOT_KEY as symbol]: ref({ status: "ready", boot }) },
		},
		attachTo: document.body,
	})
	await settle()
	return { wrapper, rt, router }
}
