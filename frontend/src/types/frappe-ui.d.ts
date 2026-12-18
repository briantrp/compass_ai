// Narrow facade: type-checking the library sources themselves is not our job (they use their own tsconfig).
declare module "frappe-ui" {
	export interface RequestOptions {
		url: string
		method?: string
		params?: Record<string, unknown>
		headers?: Record<string, string>
	}
	export function frappeRequest<T = unknown>(options: RequestOptions): Promise<T>
	// Components used by the settings pages. Loosely typed on purpose, see the note above.
	type AnyComponent = import("vue").DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>
	export const Badge: AnyComponent
	export const Button: AnyComponent
	export const Dialog: AnyComponent
	export const FormControl: AnyComponent
	export const Skeleton: AnyComponent
	export const Switch: AnyComponent
	export function setConfig(key: string, value: unknown): void
}
