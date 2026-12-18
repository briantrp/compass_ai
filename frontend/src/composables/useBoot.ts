import { inject, provide, type InjectionKey, type Ref } from "vue"
import type { BootData } from "@/types/boot"

export type BootState =
	| { status: "loading" }
	| { status: "ready"; boot: BootData }
	| { status: "failed" }

export const BOOT_KEY: InjectionKey<Readonly<Ref<BootState>>> = Symbol("compass-boot")

export function provideBoot(state: Ref<BootState>): void {
	provide(BOOT_KEY, state)
}

export function useBoot(): Readonly<Ref<BootState>> {
	const state = inject(BOOT_KEY)
	if (!state) throw new Error("useBoot() needs provideBoot() in a parent")
	return state
}
