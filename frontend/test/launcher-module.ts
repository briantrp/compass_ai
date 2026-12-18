// The launcher is plain JS without declarations; this file gives the tests a typed view of it.
// @ts-expect-error TS7016: the Frappe bundle ships no type declarations
import * as raw from "../../compass_ai/public/js/compass_launcher.bundle.js"

export interface Context {
	doctype: string
	name: string
}

export interface LauncherModule {
	isToggleKey(event: Pick<KeyboardEvent, "ctrlKey" | "metaKey" | "shiftKey" | "altKey" | "key">): boolean
	panelLayout(width: number): { width: number; mobile: boolean }
	shouldRender(boot: unknown): boolean
	sanitizeContext(context: unknown): Context | null
	contextFromRoute(route: unknown): Context | null
	init(): HTMLElement | null
	CompassLauncher: new () => HTMLElement
}

export const launcher = raw as LauncherModule
