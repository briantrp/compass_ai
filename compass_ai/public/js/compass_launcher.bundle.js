// Compass desk launcher: a round button at the bottom right and a floating chat panel above it (P25).
// Plain JS without dependencies, it must stay under 10 kB gzip (PERF-03). The panel bundle, its styles
// and the fonts are fetched on the first open, never at desk start. Colours come from desk variables only.

const MAX_DOCTYPE = 140
const MAX_NAME = 255
const PANEL_WIDTH = 600
const MOBILE_BREAKPOINT = 640
const PANEL_MARGIN = 20
const OPEN_DIALOG = '[role="dialog"][data-state="open"], [role="alertdialog"]'

// Local wrapper so the string extractor finds the texts; falls back to English without the desk translator.
const __ = (text) => (typeof window.__ === "function" ? window.__(text) : text)

export function isToggleKey(event) {
	return (
		(event.ctrlKey || event.metaKey) &&
		event.shiftKey &&
		!event.altKey &&
		typeof event.key === "string" &&
		event.key.toLowerCase() === "k"
	)
}

export function panelLayout(viewportWidth) {
	if (viewportWidth < MOBILE_BREAKPOINT) return { width: viewportWidth, mobile: true }
	return { width: PANEL_WIDTH, mobile: false }
}

export function shouldRender(boot) {
	if (typeof boot !== "object" || boot === null) return false
	const assets = boot.assets
	return boot.bubble_allowed === true && typeof assets === "object" && assets !== null && typeof assets.bubble_js === "string"
}

// Only plain strings within the limits pass; anything else is dropped, never trimmed (US-03).
export function sanitizeContext(context) {
	if (typeof context !== "object" || context === null) return null
	const { doctype, name } = context
	if (typeof doctype !== "string" || typeof name !== "string") return null
	if (!doctype || !name || doctype.length > MAX_DOCTYPE || name.length > MAX_NAME) return null
	return { doctype, name }
}

// The document the desk shows right now, from a route like ["Form", "Quotation", "SAL-QTN-2026-00001"].
// Lists, workspaces, single DocTypes, unsaved documents and Compass or Flow records give no context.
export function contextFromRoute(route) {
	if (!Array.isArray(route) || route[0] !== "Form") return null
	const [, doctype, name] = route
	if (typeof doctype !== "string" || typeof name !== "string") return null
	if (/^(Compass|Flow) /.test(doctype) || name.startsWith("new-")) return null
	return sanitizeContext({ doctype, name })
}

const STYLE = `
:host { all: initial; }
* { box-sizing: border-box; }
.bubble {
	position: fixed; right: ${PANEL_MARGIN}px; bottom: ${PANEL_MARGIN}px; z-index: 1040; width: 60px; height: 60px; padding: 0;
	border: 0; background: none; cursor: pointer; display: grid; place-items: center;
	filter: drop-shadow(0 4px 10px rgb(0 0 0 / 28%));
	transition: transform .15s ease;
}
.bubble svg { display: block; flex: none; }
.bubble:hover { transform: scale(1.06); }
.bubble:focus-visible, .panel button:focus-visible { outline: 2px solid var(--outline-gray-4, Highlight); outline-offset: 2px; }
.bubble[hidden] { display: none; }
.bubble .icon-close { display: none; }
.bubble[aria-expanded="true"] .icon-open { display: none; }
.bubble[aria-expanded="true"] .icon-close { display: block; }
.panel {
	position: fixed; right: ${PANEL_MARGIN}px; bottom: ${PANEL_MARGIN + 68}px; z-index: 1041; display: flex; flex-direction: column;
	height: min(85vh, 820px, calc(100vh - ${PANEL_MARGIN + 88}px)); max-width: 90vw; overflow: hidden; border-radius: 20px;
	background: var(--surface-white, Canvas); color: var(--ink-gray-9, CanvasText);
	border: 1px solid var(--outline-gray-2, GrayText);
	box-shadow: 0 16px 40px -8px rgb(0 0 0 / 28%), 0 2px 8px rgb(0 0 0 / 10%);
	transition: opacity .15s ease, transform .15s ease, visibility .15s;
}
.panel.mobile { inset: 0; height: auto; border-radius: 0; border: 0; }
.panel[inert] { visibility: hidden; opacity: 0; transform: translateY(8px); }
.panel:focus { outline: none; }
.mount { flex: 1; min-height: 0; }
.fail { padding: 16px; display: flex; flex-direction: column; gap: 8px; align-items: flex-start; }
.fail button { cursor: pointer; padding: 6px 12px; border-radius: 8px; border: 1px solid var(--outline-gray-3, GrayText);
	background: var(--surface-gray-2, Canvas); color: inherit; }
@media (prefers-reduced-motion: reduce) { .bubble, .panel { transition: none; } .bubble:hover { transform: none; } }
`

const ICON_ATTRS =
	'width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
	'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"'
// The dotface of Kai (face.ts, name "Kai") as a static drawing: the launcher has no Vue.
const FACE =
	'<svg class="icon-open" width="60" height="60" viewBox="0 0 80 80" preserveAspectRatio="xMidYMid meet" aria-hidden="true" focusable="false"><path d="M71.53 38.95Q70.87 40 70.14 40.96Q69.42 41.93 68.82 42.82Q68.22 43.72 67.88 44.6Q67.55 45.48 67.52 46.42Q67.49 47.37 67.7 48.42Q67.91 49.48 68.22 50.64Q68.52 51.81 68.72 53.04Q68.93 54.27 68.87 55.45Q68.82 56.64 68.4 57.67Q67.98 58.69 67.19 59.47Q66.4 60.26 65.33 60.76Q64.25 61.27 63.04 61.55Q61.83 61.83 60.63 62Q59.44 62.16 58.38 62.37Q57.33 62.58 56.47 62.97Q55.61 63.36 54.92 64Q54.23 64.65 53.63 65.54Q53.04 66.44 52.43 67.48Q51.81 68.52 51.09 69.53Q50.37 70.55 49.49 71.34Q48.61 72.14 47.59 72.57Q46.56 73 45.45 72.99Q44.34 72.99 43.23 72.59Q42.11 72.19 41.05 71.53Q40 70.87 39.04 70.14Q38.07 69.42 37.18 68.82Q36.28 68.22 35.4 67.88Q34.52 67.55 33.58 67.52Q32.63 67.49 31.58 67.7Q30.52 67.91 29.36 68.22Q28.19 68.52 26.96 68.72Q25.73 68.93 24.55 68.87Q23.36 68.82 22.33 68.4Q21.31 67.98 20.53 67.19Q19.74 66.4 19.24 65.33Q18.73 64.25 18.45 63.04Q18.17 61.83 18 60.63Q17.84 59.44 17.63 58.38Q17.42 57.33 17.03 56.47Q16.64 55.61 16 54.92Q15.35 54.23 14.46 53.63Q13.56 53.04 12.52 52.43Q11.48 51.81 10.47 51.09Q9.45 50.37 8.66 49.49Q7.86 48.61 7.43 47.59Q7 46.56 7.01 45.45Q7.01 44.34 7.41 43.23Q7.81 42.11 8.47 41.05Q9.13 40 9.86 39.04Q10.58 38.07 11.18 37.18Q11.78 36.28 12.12 35.4Q12.45 34.52 12.48 33.58Q12.51 32.63 12.3 31.58Q12.09 30.52 11.78 29.36Q11.48 28.19 11.28 26.96Q11.07 25.73 11.13 24.55Q11.18 23.36 11.6 22.33Q12.02 21.31 12.81 20.53Q13.6 19.74 14.67 19.24Q15.75 18.73 16.96 18.45Q18.17 18.17 19.37 18Q20.56 17.84 21.62 17.63Q22.67 17.42 23.53 17.03Q24.39 16.64 25.08 16Q25.77 15.35 26.37 14.46Q26.96 13.56 27.57 12.52Q28.19 11.48 28.91 10.47Q29.63 9.45 30.51 8.66Q31.39 7.86 32.41 7.43Q33.44 7 34.55 7.01Q35.66 7.01 36.77 7.41Q37.89 7.81 38.95 8.47Q40 9.13 40.96 9.86Q41.93 10.58 42.82 11.18Q43.72 11.78 44.6 12.12Q45.48 12.45 46.42 12.48Q47.37 12.51 48.42 12.3Q49.48 12.09 50.64 11.78Q51.81 11.48 53.04 11.28Q54.27 11.07 55.45 11.13Q56.64 11.18 57.67 11.6Q58.69 12.02 59.47 12.81Q60.26 13.6 60.76 14.67Q61.27 15.75 61.55 16.96Q61.83 18.17 62 19.37Q62.16 20.56 62.37 21.62Q62.58 22.67 62.97 23.53Q63.36 24.39 64 25.08Q64.65 25.77 65.54 26.37Q66.44 26.96 67.48 27.57Q68.52 28.19 69.53 28.91Q70.55 29.63 71.34 30.51Q72.14 31.39 72.57 32.41Q73 33.44 72.99 34.55Q72.99 35.66 72.59 36.77Q72.19 37.89 71.53 38.95Z" fill="LightSeaGreen"/><g transform="translate(36.05 41.94) rotate(-15.4) scale(.956)"><circle cx="-7.93" cy="0" r="3.7" fill="white"/><circle cx="7.93" cy="0" r="3.7" fill="white"/></g></svg>'
const ICON =
	FACE + '<svg class="icon-close" width="52" height="52" viewBox="0 0 52 52" aria-hidden="true" focusable="false"><circle cx="26" cy="26" r="26" style="fill:var(--ink-gray-9,CanvasText)"/><g transform="translate(14 14)" fill="none" style="stroke:var(--surface-white,Canvas)" stroke-width="2" stroke-linecap="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></g></svg>'

function el(tag, attrs = {}) {
	const node = document.createElement(tag)
	for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value)
	return node
}

export class CompassLauncher extends HTMLElement {
	constructor() {
		super()
		this.opened = false
		this.context = null
		this.handle = null
		this.loading = null
		this.onResize = () => this.layout()
		this.onKey = (event) => this.handleKey(event)
	}

	connectedCallback() {
		if (this.root) return
		this.root = this.attachShadow({ mode: "open" })
		const style = el("style")
		style.textContent = STYLE
		this.button = el("button", { class: "bubble", type: "button", "aria-label": __("Open Kai") })
		this.button.innerHTML = ICON
		this.button.addEventListener("click", () => this.toggle())
		this.panel = el("div", {
			class: "panel",
			role: "dialog",
			"aria-label": __("Kai chat panel"),
			tabindex: "-1",
			inert: "",
		})
		this.mountPoint = el("div", { class: "mount" })
		this.panel.append(this.mountPoint)
		this.panel.addEventListener("keydown", (event) => {
			if (event.key !== "Escape" || event.defaultPrevented) return
			// an open dialog or select inside the panel takes the Escape first
			if (this.mountPoint.shadowRoot?.querySelector(OPEN_DIALOG)) return
			this.close()
		})
		this.root.append(style, this.button, this.panel)
		this.followPage()
		document.addEventListener("keydown", this.onKey)
		window.addEventListener("resize", this.onResize)
		this.layout()
	}

	disconnectedCallback() {
		document.removeEventListener("keydown", this.onKey)
		window.removeEventListener("resize", this.onResize)
	}

	// The chip in the panel follows the page: SPA navigation fires the router change event.
	followPage() {
		const update = () => {
			const next = contextFromRoute(window.frappe?.get_route?.())
			if (JSON.stringify(next) === JSON.stringify(this.context)) return
			this.context = next
			this.handle?.setContext(next)
		}
		update()
		window.frappe?.router?.on?.("change", () => setTimeout(update))
	}

	handleKey(event) {
		if (!isToggleKey(event)) return
		event.preventDefault()
		this.toggle()
	}

	layout() {
		const { width, mobile } = panelLayout(window.innerWidth)
		this.panel.classList.toggle("mobile", mobile)
		this.panel.style.width = mobile ? "" : `${width}px`
		// the panel has its own close button on a phone and covers the round button
		this.button.hidden = this.opened && mobile
	}

	isOpen() {
		return this.opened
	}

	open(options = {}) {
		if (options.context !== undefined) {
			this.context = sanitizeContext(options.context)
			this.handle?.setContext(this.context)
		}
		if (this.opened) return
		this.opened = true
		this.panel.removeAttribute("inert")
		this.button.setAttribute("aria-label", __("Close Kai"))
		this.button.setAttribute("aria-expanded", "true")
		this.layout()
		this.panel.focus()
		this.ensurePanel()
	}

	close() {
		if (!this.opened) return
		this.opened = false
		this.panel.setAttribute("inert", "")
		this.button.setAttribute("aria-label", __("Open Kai"))
		this.button.setAttribute("aria-expanded", "false")
		this.layout()
		this.button.focus()
	}

	toggle() {
		if (this.opened) this.close()
		else this.open()
	}

	// First open loads panel code, styles and fonts; a second open reuses the mounted panel.
	ensurePanel() {
		if (this.handle || this.loading) return
		this.loading = this.loadPanel()
			.catch(() => this.showFailure())
			.finally(() => {
				this.loading = null
			})
	}

	async loadPanel() {
		const assets = window.frappe.boot.compass.assets
		this.addFonts(assets.fonts_css)
		for (const href of assets.preload || []) this.preload(href)
		const [module, styles] = await Promise.all([
			import(/* @vite-ignore */ assets.bubble_js),
			Promise.all((assets.bubble_css || []).map((url) => fetch(url).then((r) => (r.ok ? r.text() : Promise.reject(r))))),
		])
		this.mountPoint.replaceChildren()
		// the bundle registers itself: Vite removes the unused entry export
		const mount = window.compassBubble?.mount ?? module.mount
		this.handle = await mount(this.mountPoint, {
			styles,
			context: this.context,
			onClose: () => this.close(),
			onNavigate: (url) => {
				window.location.assign(url)
			},
		})
	}

	// @font-face does not work inside a shadow root, so the rules go into the document head.
	addFonts(href) {
		if (!href || document.head.querySelector("link[data-compass-fonts]")) return
		document.head.append(el("link", { rel: "stylesheet", href, "data-compass-fonts": "" }))
	}

	preload(href) {
		document.head.append(el("link", { rel: "modulepreload", href }))
	}

	showFailure() {
		const box = el("div", { class: "fail", role: "alert" })
		const text = el("p")
		text.textContent = __("Chat could not be started")
		const retry = el("button", { type: "button" })
		retry.textContent = __("Reload")
		retry.addEventListener("click", () => {
			this.mountPoint.replaceChildren()
			this.ensurePanel()
		})
		box.append(text, retry)
		this.mountPoint.replaceChildren(box)
		retry.focus()
	}
}

export function init() {
	const boot = window.frappe?.boot?.compass
	if (!shouldRender(boot) || window.compassLauncher) return null
	if (!customElements.get("compass-launcher")) customElements.define("compass-launcher", CompassLauncher)
	const launcher = document.createElement("compass-launcher")
	document.body.append(launcher)
	window.compassLauncher = {
		open: (options) => launcher.open(options),
		close: () => launcher.close(),
		toggle: () => launcher.toggle(),
		isOpen: () => launcher.isOpen(),
	}
	return launcher
}

if (typeof window !== "undefined" && window.frappe?.boot) {
	const run = () => init()
	if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run)
	else run()
}
