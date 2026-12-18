// Adapted from AI Elements Vue (Apache License 2.0, Copyright 2025 cwandev), see THIRD-PARTY-NOTICES.md.
import type { TokenUsage } from '../types'
import type { ComputedRef, InjectionKey } from 'vue'
import { inject } from 'vue'

export type ModelId = string

export interface ContextContextValue {
  usedTokens: ComputedRef<number>
  maxTokens: ComputedRef<number>
  usage: ComputedRef<TokenUsage | undefined>
  modelId: ComputedRef<ModelId | undefined>
}

export const ContextKey: InjectionKey<ContextContextValue>
  = Symbol('ContextContext')

export function useContextValue(): ContextContextValue {
  const context = inject<ContextContextValue>(ContextKey)
  if (!context) {
    throw new Error('Context components must be used within Context')
  }
  return context
}
