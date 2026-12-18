// Adapted from AI Elements Vue (Apache License 2.0, Copyright 2025 cwandev), see THIRD-PARTY-NOTICES.md.
import { inject, type InjectionKey, type Ref } from "vue"

export interface ConversationContext {
	isAtBottom: Ref<boolean>
	scrollToBottom: () => void
}

export const ConversationKey: InjectionKey<ConversationContext> = Symbol("ConversationContext")

export function useConversationContext(): ConversationContext {
	const context = inject(ConversationKey)
	if (!context) throw new Error("ConversationScrollButton must be used inside <Conversation>")
	return context
}
