# Preparation review diagnostics

The batch progress file records allowlisted `reasons` and `provider_failures` for deferred windows. `provider_connection_or_timeout` covers both connection errors and timeouts because the current bridge does not distinguish them. HTTP authentication, rate-limit and server categories are sanitized; `provider_failure_unknown` does not preserve arbitrary provider text. Worker validation, lease, source changes, output truncation, and budget issues are reported separately when observable. No source text, API keys, provider bodies or raw exception messages are included in progress.

A previously recorded generic `deferred` result cannot be diagnosed retrospectively. Existing attempt counters remain authoritative and are not reset. A reservation is recorded before the send and does not prove the provider received the request. A successful response is an unverified hypothesis, not a confirmed defect or readiness finding.
