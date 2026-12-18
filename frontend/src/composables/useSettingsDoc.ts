import { computed, onBeforeUnmount, onMounted, ref, type ComputedRef, type Ref } from "vue"
import { onBeforeRouteLeave } from "vue-router"
import { getDoc, saveDoc } from "@/api/settings"
import type { ApiResult } from "@/api/client"
import { __ } from "@/i18n/translate"
import type { DocBase } from "@/types/admin"
import type { LoadState } from "@/types/state"

export interface SettingsDocHandle<T> {
	doc: Ref<T | null>
	state: Ref<LoadState>
	dirty: ComputedRef<boolean>
	conflict: Ref<boolean>
	save(override?: T): Promise<ApiResult<T>>
	reset(): void
	reload(): Promise<void>
	adopt(value: T): void
}

const clone = <T>(value: T): T => JSON.parse(JSON.stringify(value)) as T

/** Loads one document, tracks edits and warns before they are lost. A timestamp conflict never overwrites. */
export function useSettingsDoc<T extends DocBase & { doctype: string }>(
	doctype: string,
	name: string,
	parse: (raw: unknown) => T | null,
	initial?: T,
): SettingsDocHandle<T> {
	const doc = ref<T | null>(null) as Ref<T | null>
	const state = ref<LoadState>({ status: "idle" })
	const conflict = ref(false)
	const loaded = ref<string>("")

	const dirty = computed(() => doc.value !== null && JSON.stringify(doc.value) !== loaded.value)

	function adopt(value: T): void {
		doc.value = clone(value)
		loaded.value = JSON.stringify(value)
	}

	async function reload(): Promise<void> {
		state.value = { status: "loading" }
		conflict.value = false
		const result = await getDoc(doctype, name, parse)
		if (result.ok) {
			adopt(result.data)
			state.value = { status: "ready" }
		} else {
			state.value = { status: "error", error: result.error }
		}
	}

	/** `override` lets a form add transient fields (a new password) without storing them in `doc`. */
	async function save(override?: T): Promise<ApiResult<T>> {
		const body = override ?? doc.value
		if (body === null) return { ok: false, error: { code: "unknown", message: "", status: 0 } }
		const result = await saveDoc(body, parse)
		if (result.ok) {
			adopt(result.data)
			conflict.value = false
		} else if (result.error.status === 409) {
			conflict.value = true
			result.error.message = __("Someone else changed this. Reload to see the latest version.")
		}
		return result
	}

	function reset(): void {
		if (loaded.value) doc.value = JSON.parse(loaded.value) as T
	}

	const leave = (event: BeforeUnloadEvent): void => {
		if (dirty.value) event.preventDefault()
	}
	onMounted(() => {
		window.addEventListener("beforeunload", leave)
		if (initial) {
			adopt(initial)
			state.value = { status: "ready" }
		} else {
			void reload()
		}
	})
	onBeforeUnmount(() => window.removeEventListener("beforeunload", leave))
	onBeforeRouteLeave(() => {
		if (dirty.value && !window.confirm(__("You have unsaved changes. Leave anyway?"))) return false
		return true
	})

	return { doc, state, dirty, conflict, save, reset, reload, adopt }
}
