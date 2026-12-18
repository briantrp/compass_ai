// Adapted from AI Elements Vue (Apache License 2.0, Copyright 2025 cwandev), see THIRD-PARTY-NOTICES.md.
import type { InjectionKey, Ref } from 'vue'
import { inject } from 'vue'

export const ChainOfThoughtContextKey: InjectionKey<Ref<boolean>> = Symbol(
  'ChainOfThoughtContext',
)

export function useChainOfThought() {
  const isOpen = inject(ChainOfThoughtContextKey)

  if (!isOpen) {
    throw new Error(
      'useChainOfThought must be used within a <ChainOfThought> component',
    )
  }

  const setIsOpen = (open: boolean) => {
    isOpen.value = open
  }

  return { isOpen, setIsOpen }
}
