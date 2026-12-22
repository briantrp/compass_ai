from __future__ import annotations

ROLE_USER = "Compass User"
ROLE_ADMIN = "Compass Admin"
ROLE_AGENT_BUILDER = "Compass Agent Builder"
ROLES = (ROLE_USER, ROLE_ADMIN, ROLE_AGENT_BUILDER)

# settings defaults
DEFAULT_RETENTION_DAYS = 90
DEFAULT_AUDIT_RETENTION_DAYS = 365
DEFAULT_DAILY_TOKEN_LIMIT = 200_000

# chat loop and job (seconds unless the name says otherwise)
MAX_STEPS = 8
MAX_TOOL_CALLS_PER_STEP = 4
MAX_TOOL_CALLS_PER_TURN = 12
CHAT_JOB_TIMEOUT_S = 900
LOOP_MAX_SECONDS = 600
STALE_MESSAGE_S = 960  # CHAT_JOB_TIMEOUT_S plus 60
MESSAGE_CONTENT_MAX_CHARS = 32_000
REASONING_MAX_CHARS = 20_000  # stored thinking per answer; shown collapsed, never sent back to the model
MAX_CONCURRENT_TURNS = 2
STREAM_FLUSH_MS = 50
SUMMARY_FLUSH_MS = 120  # summary deltas: fewer, larger events than the chat, one short text
SUMMARY_READ_CHECK_S = 5  # at most this often the stream re-checks the read right
DB_FLUSH_S = 2

# prompt and tool results
MAX_OUTPUT_TOKENS = 4_096  # reasoning models spend part of it thinking
SUMMARY_MAX_TOKENS = 4_096  # reasoning models count their thinking against the limit
PROMPT_BUDGET_TOKENS = 24_000  # assumption, no model window known
HISTORY_MAX_MESSAGES = 40
TOOL_RESULT_MAX_ROWS = 20
TOOL_RESULT_MAX_CHARS = 8_000
FIELD_VALUE_MAX_CHARS = 2_000
TOOL_ARGS_MAX_BYTES = 8_192
TOOL_TABLE_MAX_CHARS = 6_000  # text tables stay under TOOL_RESULT_MAX_CHARS with their wrapper keys
AGGREGATE_MAX_GROUPS = 50
REPORT_MAX_ROWS = 50
REPORT_MAX_COLUMNS = 12
REPORT_CELL_MAX_CHARS = 120
DESCRIBE_MAX_SELECT_VALUES = 15
ACTIVITY_TEXT_MAX_CHARS = 300
LINKED_MAX_DOCTYPES_SCANNED = 40

# rag
CHUNK_SIZE = 1_000  # characters
CHUNK_OVERLAP = 200  # characters
RAG_K_DEFAULT = 6
RAG_K_MAX = 10
CANDIDATE_FACTOR = 4
CANDIDATE_MAX = 200
RAG_ROUNDS = 3
EMBED_BATCH = 64
INDEX_BATCH_DOCS = 500
MAX_CHUNKS_PER_DOC = 200
MAX_CHILD_ROWS = 50
RECONCILE_MAX_DOCS = 500
RECONCILE_MAX_ORPHANS = 5_000

# outbound provider calls
CONNECT_TIMEOUT_S = 10
READ_TIMEOUT_S = 60
TOTAL_TIMEOUT_S = 180
MAX_STREAM_BYTES = 4 * 1024 * 1024
MAX_BODY_BYTES = 2 * 1024 * 1024
MAX_EMBED_BYTES = 8 * 1024 * 1024
RETRIES = 2  # only before the first byte; 429, 5xx, timeout
RETRY_BACKOFF_S = (1, 3)
RETRY_AFTER_MAX_S = 10

# summary, skills, prompt contributions
SUMMARY_MAX_INPUT_CHARS = 24_000
SUMMARY_JOB_TIMEOUT_S = 300
NEXT_STEPS_MAX_TOOL_ROUNDS = 3  # model turns that may call tools, then one answer turn without tools
NEXT_STEPS_JOB_TIMEOUT_S = 300
NEXT_STEPS_MAX_TOKENS = 4_096
RESULT_MAX_CHARS = 8_000  # realtime payload of the summary result
SKILL_MAX_CHARS = 8_000
SKILL_CATALOG_MAX = 40
CONTRIBUTION_MAX_CHARS = 2_000

# cache keys and lifetimes (frappe.cache adds the site scope itself)
CACHE_STOP = "compass:stop:{message}"
CACHE_STOP_TTL_S = 600
CACHE_VECTOR_OK = "compass:vector_ok"
CACHE_VECTOR_OK_TTL_S = 3_600
CACHE_CATALOG = "compass:catalog:{site}"
CACHE_CATALOG_TTL_S = 300
CACHE_SKILLS_HOOK = "compass:skills_hook"
CACHE_INDEXED_DOCTYPES = "compass:indexed_doctypes"
