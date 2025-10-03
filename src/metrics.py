# Track duration of the cache_embeddings function
from prometheus_client import Summary, Counter, Histogram
import  time

#####################################################################
###                         Admin APIs                            ### 
#####################################################################
CACHE_EMBEDDINGS_DURATION = Histogram(
    "cache_embeddings_duration_seconds",
    "Time taken to cache embeddings",
    ["business_scope"]  # "single" or "all"
)

# Count successes/failures
CACHE_EMBEDDINGS_TOTAL = Counter(
    "cache_embeddings_total",
    "Total number of cache_embeddings runs",
    ["status", "business_scope"]
)


# For cache_prompts
CACHE_PROMPTS_DURATION = Histogram(
    "cache_prompts_duration_seconds",
    "Time taken to cache prompts",
    ["business_scope"]
)

CACHE_PROMPTS_TOTAL = Counter(
    "cache_prompts_total",
    "Total number of cache_prompts runs",
    ["status", "business_scope"]
)

# For cache_users
CACHE_USERS_DURATION = Histogram(
    "cache_users_duration_seconds",
    "Time taken to cache users"
)

CACHE_USERS_TOTAL = Counter(
    "cache_users_total",
    "Total number of cache_users runs",
    ["status"]
)

#------------------- sync_data ------------------------------------ 
SYNC_DATA_DURATION = Histogram(
    "sync_data_duration_seconds",
    "Time taken to complete /admin/sync_data endpoint",
    ["scope"]  # scope: "business" or "all"
)

SYNC_DATA_REQUESTS_TOTAL = Counter(
    "sync_data_requests_total",
    "Total /admin/sync_data requests",
    ["status", "scope"]
)

#####################################################################
###                         feedback                              ### 
#####################################################################
FEEDBACK_DURATION = Histogram(
    "feedback_duration_seconds",
    "Time taken to handle /api/feedback POST request",
    ["status"]  # status: success, invalid_input, failure
)

FEEDBACK_REQUESTS_TOTAL = Counter(
    "feedback_requests_total",
    "Total number of feedback API requests",
    ["status", "is_correct"]  # is_correct: "true", "false", "unknown"
)

#####################################################################
###                  question_flash                               ### 
#####################################################################

QUESTION_FLASH_DURATION = Histogram(
    "question_flash_duration_seconds",
    "Request processing time for /api/question_flash",
    ["status", "business_id"]
)

QUESTION_FLASH_TOTAL = Counter(
    "question_flash_requests_total",
    "Total number of /api/question_flash requests",
    ["status", "business_id"]
)

QUESTION_FLASH_FAILURES = Counter(
    "question_flash_failures_total",
    "Total failures by business_id",
    ["business_id"]
)

#####################################################################
###                  ollama_prompt                                ### 
#####################################################################

OLLAMA_PROMPT_DURATION = Histogram(
    "ollama_prompt_duration_seconds",
    "Request processing time for /api/ollama_prompt",
    ["status", "business_id"]
)

OLLAMA_PROMPT_TOTAL = Counter(
    "ollama_prompt_requests_total",
    "Total number of /api/ollama_prompt requests",
    ["status", "business_id"]
)

OLLAMA_PROMPT_FAILURES = Counter(
    "ollama_prompt_failures_total",
    "Total failures by business_id",
    ["business_id"]
)


#---------------------------------------------------------------------

REPLICATE_CALL_TIME = Histogram(
    "replicate_call_duration_seconds",
    "Time spent in replicate call",
    ["model_name"]
)

REPLICATE_CALL_FAILURES = Counter(
    "replicate_call_failures_total",
    "Total number of failed replicate calls",
    ["model_name", "error_type"]
)

REPLICATE_CALL_TOTAL = Counter(
    "replicate_call_total",
    "Total number of replicate calls",
    ["model_name"]
)

# Track total HTTP requests
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP Requests",
    ["method", "endpoint"]
)

# Track request latency with optimized buckets
# REQUEST_LATENCY = Histogram("http_request_latency_seconds", "HTTP Request Latency", ["endpoint"])
REQUEST_LATENCY = Histogram(
    "http_request_latency_seconds",
     "HTTP Request Latency",["route"],
     buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10, 15, 20, 25]
)

# Grouped performance metrics (for external APIs, DB, etc.)
PERF_TIMINGS = Histogram(
    "app_operation_duration_seconds",
    "Durations of various operations",
    ["operation"],
    buckets=[0.001, 0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10, 15, 20, 25]
)

API_REQUEST_TIME = Histogram("external_api_duration_seconds", "External API call time", ["api_endpoint"])
DB_QUERY_TIME = Histogram("db_query_duration_seconds", "Database query time", ["query_type"])
GET_RELEVANCE_DURATION = Histogram(
    "get_relevance_duration_seconds",  
    "Time spent executing the get_relevance_category_with_embeddings method",  
    # Optional labels (e.g., ["model_version"] if you want to track versions)
)
FIRST_CALL_TIME = Summary("first_call_seconds", "Time for first call in legacy model")

