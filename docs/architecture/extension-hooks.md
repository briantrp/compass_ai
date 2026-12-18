# Extension hooks (planned contract)

Status: draft, to be fixed by the first plan. Changing it is a `/change`.

Consumers and `compass_enterprise` use these keys in their `hooks.py`:

| Hook | Purpose |
|---|---|
| `compass_tools` | Register tool classes |
| `compass_tool_policies` | Pre-call policy check (allow / deny / ask user); used by Enterprise for role and field limits |
| `compass_knowledge_sources` | DocTypes and attachments offered to RAG (admin switches per app) |
| `compass_skills` | Skill markdown files |
| `compass_prompt_contributions` | Text added to the system prompt |
| `compass_audit_sinks` | Receive audit events |
