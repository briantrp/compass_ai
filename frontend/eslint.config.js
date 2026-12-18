import tseslint from "typescript-eslint"
import vue from "eslint-plugin-vue"
import a11y from "eslint-plugin-vuejs-accessibility"

export default tseslint.config(
	{ ignores: ["dist/**", "node_modules/**", "coverage/**"] },
	...tseslint.configs.recommended,
	...vue.configs["flat/essential"],
	...a11y.configs["flat/recommended"],
	{
		files: ["**/*.vue"],
		languageOptions: { parserOptions: { parser: tseslint.parser } },
	},
	{
		files: ["**/*.{ts,vue}"],
		rules: {
			"vue/no-v-html": "error",
			"no-eval": "error",
			"no-implied-eval": "error",
			"no-new-func": "error",
			"@typescript-eslint/no-explicit-any": "error",
			"@typescript-eslint/ban-ts-comment": ["error", { "ts-expect-error": "allow-with-description" }],
			"@typescript-eslint/consistent-type-assertions": [
				"error",
				{ assertionStyle: "as", objectLiteralTypeAssertions: "never" },
			],
			"vue/component-api-style": ["error", ["script-setup"]],
			"vue/block-order": ["error", { order: ["script", "template", "style"] }],
			"vue/require-explicit-emits": "error",
			"vue/no-mutating-props": "error",
			"vue/max-lines-per-block": ["error", { template: 100 }],
			"max-lines": ["error", { max: 300 }],
			"vue/multi-word-component-names": "off",
			"no-restricted-syntax": [
				"error",
				{ selector: "TSEnumDeclaration", message: "Use a union type instead of an enum." },
				{
					selector: "Literal[value=/#[0-9a-fA-F]{6}/]",
					message: "Colour literals belong in styles/tokens.css only.",
				},
			],
		},
	},
	{
		// vendored shadcn-vue and AI Elements sources: the form controls get their label from the caller, and
		// the group click only moves focus into the field (a keyboard user is already in it)
		files: ["src/chat/ui/**/*.vue", "src/components/ai-elements/**/*.vue"],
		rules: {
			"vuejs-accessibility/form-control-has-label": "off",
			"vuejs-accessibility/no-static-element-interactions": "off",
			"vuejs-accessibility/click-events-have-key-events": "off",
			"vue/max-lines-per-block": "off",
		},
	},
	{ files: ["test/**/*.ts"], rules: { "no-restricted-syntax": "off", "max-lines": "off" } },
)
