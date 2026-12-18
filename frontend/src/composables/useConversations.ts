import { computed } from "vue"
import { useChatStore } from "@/stores/chat"

export function useConversations() {
	const store = useChatStore()
	return {
		items: computed(() => store.conversations),
		state: computed(() => store.listState),
		hasMore: computed(() => store.hasMore),
		loadMore: () => store.loadMore(),
		select: (id: string | null) => store.select(id),
		remove: (id: string) => store.remove(id).then(() => undefined),
	}
}
