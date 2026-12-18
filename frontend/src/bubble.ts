import { createPinia } from "pinia"
import { createApp, h, ref, shallowRef, type App } from "vue"
import ChatPanel from "@/chat/views/ChatPanel.vue"
import SummaryDialog from "@/chat/views/SummaryDialog.vue"
import type { SummaryView } from "@/chat/summary"
import panelCss from "@/styles/panel.css?inline"
import type { BootTransport } from "@/types/boot"

const CLOSE_ANIMATION_MS = 200

export interface BubbleContext {
	doctype: string
	name: string
}

export interface BubbleOptions {
	/** Extra CSS texts, fetched by the launcher; the panel's own CSS is bundled. */
	styles: readonly string[]
	context: BubbleContext | null
	onClose: () => void
	onNavigate: (url: string) => void
}

export interface BubbleHandle {
	unmount(): void
	setContext(context: BubbleContext | null): void
}

/** Theme follows the desk: `data-theme` on `<html>` is copied to the host (tokens use `:host([data-theme])`). */
function followTheme(host: HTMLElement): () => void {
	const html = document.documentElement
	const sync = () => {
		const value = html.getAttribute("data-theme")
		if (value) host.setAttribute("data-theme", value)
		else host.removeAttribute("data-theme")
	}
	sync()
	const observer = new MutationObserver(sync)
	observer.observe(html, { attributes: true, attributeFilter: ["data-theme"] })
	return () => observer.disconnect()
}

const PROPERTY_RULE = /@property\s+--[\w-]+\s*\{[^}]*\}/g
const PROPERTY_MARK = "data-compass-properties"

/**
 * Tailwind 4 registers its variables with `@property`, and browsers ignore that rule inside a shadow root.
 * Without it shadows, rings and transforms lose their defaults. The registrations are global by nature, so
 * they go once into the document head (only `--tw-*` names, which the desk does not use).
 */
function registerProperties(texts: readonly string[]): void {
	if (document.head.querySelector(`style[${PROPERTY_MARK}]`)) return
	const rules = texts.flatMap((text) => text.match(PROPERTY_RULE) ?? [])
	if (rules.length === 0) return
	const style = document.createElement("style")
	style.setAttribute(PROPERTY_MARK, "")
	style.textContent = rules.join("\n")
	document.head.append(style)
}

function applyStyles(root: ShadowRoot, texts: readonly string[]): void {
	try {
		const sheets = texts.map((text) => {
			const sheet = new CSSStyleSheet()
			sheet.replaceSync(text)
			return sheet
		})
		root.adoptedStyleSheets = sheets
	} catch {
		// no constructable stylesheets: plain <style> elements do the same
		for (const text of texts) {
			const style = document.createElement("style")
			style.textContent = text
			root.append(style)
		}
	}
}

/** The desk owns the session: csrf, site name and socket port come from `frappe`, not from a page boot. */
export function deskTransport(): BootTransport {
	const desk = window.frappe
	const boot = desk?.boot ?? {}
	const port = boot.socketio_port
	const user = boot.user as { first_name?: unknown } | undefined
	return {
		csrf_token: desk?.csrf_token ?? window.csrf_token ?? "",
		site_name: typeof boot.sitename === "string" ? boot.sitename : window.location.hostname,
		socketio_port: typeof port === "number" ? port : null,
		lang: typeof boot.lang === "string" ? boot.lang : "en",
		first_name: typeof user?.first_name === "string" ? user.first_name : "",
	}
}

export async function mount(host: HTMLElement, options: BubbleOptions): Promise<BubbleHandle> {
	const root = host.shadowRoot ?? host.attachShadow({ mode: "open" })
	registerProperties([panelCss])
	applyStyles(root, [panelCss, ...options.styles])
	const stopTheme = followTheme(host)
	const target = document.createElement("div")
	target.style.height = "100%"
	root.append(target)

	const transport = deskTransport()
	window.csrf_token = transport.csrf_token
	// a ref, so a new form context reaches the open panel without losing the running conversation
	const context = shallowRef(options.context)
	const app: App = createApp({
		render: () =>
			h(ChatPanel, {
				transport,
				context: context.value,
				onClose: options.onClose,
				onNavigate: options.onNavigate,
			}),
	})
	app.use(createPinia())
	// overlays portal into the shadow root, see spike S1
	app.provide("shadowRoot", root)
	app.mount(target)

	return {
		unmount() {
			app.unmount()
			stopTheme()
			target.remove()
		},
		setContext(next) {
			context.value = next
		},
	}
}

export interface SummaryOptions {
	/** Extra CSS texts, fetched by the caller (same as the panel). */
	styles: readonly string[]
	doctype: string
	name: string
	/** The dialog was closed (button, Escape or click outside); the caller forgets it. */
	onClose: () => void
	/** The user asked for next steps with the button under the summary. */
	onNextSteps: () => void
}

export interface SummaryHandle {
	update(view: SummaryView): void
	close(): void
}

/** The summary dialog of a desk form: own host element and shadow root, shown at once, updated by the caller. */
export async function openSummary(options: SummaryOptions): Promise<SummaryHandle> {
	const host = document.createElement("div")
	// no box of its own, but above the desk modals: the dialog inside is fixed to the viewport
	host.style.cssText = "position:fixed;top:0;left:0;width:0;height:0;z-index:1100"
	document.body.append(host)
	const root = host.attachShadow({ mode: "open" })
	registerProperties([panelCss])
	applyStyles(root, [panelCss, ...options.styles])
	const stopTheme = followTheme(host)
	const target = document.createElement("div")
	root.append(target)

	const view = ref<SummaryView>({ phase: "waiting", text: "", errorKind: "" })
	const open = ref(true)
	let closed = false
	function finish(): void {
		if (closed) return
		closed = true
		options.onClose()
		// leave time for the closing animation, then remove the host
		setTimeout(() => {
			app.unmount()
			stopTheme()
			host.remove()
		}, CLOSE_ANIMATION_MS)
	}
	const app: App = createApp({
		render: () =>
			h(SummaryDialog, {
				doctype: options.doctype,
				name: options.name,
				view: view.value,
				onNextSteps: options.onNextSteps,
				open: open.value,
				"onUpdate:open": (next: boolean) => {
					open.value = next
					if (!next) finish()
				},
			}),
	})
	app.provide("shadowRoot", root)
	app.mount(target)

	return {
		update(next) {
			view.value = next
		},
		close() {
			open.value = false
			finish()
		},
	}
}

// Vite tree-shakes the unused entry export `mount`, and keeping entry signatures splits the CSS off the
// main entry. A side effect on window is kept by the bundler, so the launcher finds the function there.
window.compassBubble = { mount, openSummary }
