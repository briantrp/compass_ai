import { inject, provide, type InjectionKey } from "vue"

const USER_NAME_KEY: InjectionKey<string> = Symbol("compass-user-name")

export function provideUserName(name: string): void {
	provide(USER_NAME_KEY, name)
}

/** First name of the signed-in user; empty when the page did not send one. */
export function useUserName(): string {
	return inject(USER_NAME_KEY, "")
}
