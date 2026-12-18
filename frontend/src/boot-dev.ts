import { loadBoot } from "@/api/chat"
import { readBoot, type BootResult } from "@/boot"

/**
 * `yarn dev` has no Jinja page, so no `__COMPASS_BOOT__`: ask API-06 instead.
 * The site name and socket port come from the Vite env (`VITE_COMPASS_SITE`, `VITE_COMPASS_SOCKET_PORT`).
 */
export async function resolveBoot(raw: unknown): Promise<BootResult> {
	if (raw !== undefined || !import.meta.env.DEV) return readBoot(raw)
	const result = await loadBoot()
	const transport = {
		csrf_token: window.csrf_token ?? "",
		site_name: String(import.meta.env.VITE_COMPASS_SITE ?? location.hostname),
		socketio_port: Number(import.meta.env.VITE_COMPASS_SOCKET_PORT ?? 9000),
		lang: navigator.language.slice(0, 2) || "en",
	}
	return readBoot({ transport, boot: result.ok ? result.data : null })
}
