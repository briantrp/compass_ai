// Adapted from AI Elements Vue (Apache License 2.0, Copyright 2025 cwandev), see THIRD-PARTY-NOTICES.md.
import { inject, type ComputedRef, type InjectionKey, type Ref } from "vue"

export interface ReasoningContext {
	isStreaming: ComputedRef<boolean>
	isOpen: Ref<boolean>
}

export const ReasoningKey: InjectionKey<ReasoningContext> = Symbol("ReasoningContext")

export function useReasoningContext(): ReasoningContext {
	const context = inject(ReasoningKey)
	if (!context) throw new Error("Reasoning parts must be used inside <Reasoning>")
	return context
}
