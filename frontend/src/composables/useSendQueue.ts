import { ref, watch, type Ref } from "vue"
import type { StreamState } from "@/api/stream"

export interface QueuedMessage {
	id: number
	text: string
}

/**
 * Questions typed while Kai answers wait here and go out one by one when the answer is over.
 * After an error the queue pauses, so a failing provider does not eat the whole list.
 */
export function useSendQueue(state: Ref<StreamState>, sendNow: (text: string) => Promise<unknown>) {
	const items = ref<QueuedMessage[]>([])
	let next = 0

	const busy = () => state.value.status === "waiting" || state.value.status === "streaming"

	function add(text: string): void {
		items.value = [...items.value, { id: next++, text }]
	}

	function remove(id: number): void {
		items.value = items.value.filter((item) => item.id !== id)
	}

	watch(
		() => state.value.status,
		(status) => {
			if (status !== "done" && status !== "stopped") return
			const [first, ...rest] = items.value
			if (!first || busy()) return
			items.value = rest
			void sendNow(first.text)
		},
	)

	return { items, add, remove }
}
