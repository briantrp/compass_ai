import { ref } from "vue"
import type { ApiResult } from "@/api/client"
import type { ApiError } from "@/api/errors"
import { __ } from "@/i18n/translate"

/** Shared state for a save bar: busy flag, error and the "Saved." message. */
export function useSaveFlow<T>(save: () => Promise<ApiResult<T>>) {
	const saving = ref(false)
	const error = ref<ApiError | null>(null)
	const message = ref("")

	async function run(): Promise<void> {
		saving.value = true
		error.value = null
		message.value = ""
		const result = await save()
		saving.value = false
		if (result.ok) message.value = __("Saved.")
		else error.value = result.error
	}
	return { saving, error, message, run }
}
