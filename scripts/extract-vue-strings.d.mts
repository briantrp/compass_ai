export interface Extracted {
	msgid: string
	file: string
	line: number
}
export function extractStrings(source: string, file: string): Extracted[]
export function findDynamicCalls(source: string, file: string): { file: string; line: number }[]
