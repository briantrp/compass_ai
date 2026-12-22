app_name = "compass_ai"
app_title = "Compass for Frappe"
app_publisher = "Infometis AG"
app_description = "AI platform for Frappe: bring your own model, search, tools and skills."
app_email = "dev@infometis.invalid"
app_license = "AGPL-3.0-only"
required_apps = ["frappe"]

after_install = "compass_ai.install.after_install"
after_build = "compass_ai.build.after_build"

# the SPA lives under /compass, the router handles the sub paths
website_route_rules = [{"from_route": "/compass/<path:app_path>", "to_route": "compass"}]

# Desk launcher (P25): a tiny script, the chat panel itself loads on first open.
app_include_js = ["compass_launcher.bundle.js", "compass_forms.bundle.js"]
boot_session = "compass_ai.boot.boot_session"

# Apps screen entry (P27); the only Desk entry point, there is no workspace
add_to_apps_screen = [
	{
		"name": "compass_ai",
		"logo": "/assets/compass_ai/images/compass.svg",
		"title": "Compass",
		"route": "/compass/chat",
		"has_permission": "compass_ai.boot.can_see_app",
		"sequence_id": 20,
	}
]

after_migrate = [
	"compass_ai.install.after_migrate",
	"compass_ai.install.ensure_indexes",
	"compass_ai.rag.state.on_migrate",
	"compass_ai.tools.registry.clear_catalog_cache",
	"compass_ai.skills.loader.clear_cache",
]

# Conversations and messages are private to their owner (PERM-02).
has_permission = {
	"Compass Action": "compass_ai.permissions.has_session_permission",
	"Compass Agent": "compass_ai.permissions.has_session_permission",
	"Compass Agent Run": "compass_ai.permissions.has_session_permission",
	"Compass Conversation": "compass_ai.permissions.has_session_permission",
	"Compass Message": "compass_ai.permissions.has_session_permission",
}

permission_query_conditions = {
	"Compass Action": "compass_ai.permissions.session_query_conditions",
	"Compass Agent": "compass_ai.permissions.session_query_conditions",
	"Compass Agent Run": "compass_ai.permissions.session_query_conditions",
	"Compass Conversation": "compass_ai.permissions.session_query_conditions",
	"Compass Message": "compass_ai.permissions.session_query_conditions",
}

# the built-in audit log is one sink among those other apps may register
compass_audit_sinks = ["compass_ai.audit_store.record"]

# Later PRs add keys here, never replace the dict.
doc_events = {
	"DocShare": {"validate": "compass_ai.permissions.block_share"},
	"Compass Provider": {"on_update": "compass_ai.rag.state.on_provider_update"},
	"Compass Settings": {
		"on_update": ["compass_ai.rag.state.on_settings_update", "compass_ai.rag.indexer.on_settings_update"]
	},
	"User": {
		"on_trash": ["compass_ai.retention.delete_user_data", "compass_ai.agents.cleanup.delete_user_data"]
	},
	"*": {
		"after_insert": "compass_ai.rag.indexer.on_doc_update",
		"on_update": "compass_ai.rag.indexer.on_doc_update",
		"on_trash": "compass_ai.rag.indexer.on_doc_update",
	},
}

# scheduled agents: a run that waits for approval ends when its proposals are decided
compass_action_decided = ["compass_ai.agents.approvals.on_action_decided"]

scheduler_events = {
	"all": ["compass_ai.agents.scheduler.tick"],
	"daily": [
		"compass_ai.actions.service.expire_pending",
		"compass_ai.retention.run",
		"compass_ai.audit_store.purge",
		"compass_ai.agents.cleanup.purge_runs",
	],
	"hourly": ["compass_ai.rag.indexer.reconcile", "compass_ai.chat.service.mark_stale_messages"],
}
