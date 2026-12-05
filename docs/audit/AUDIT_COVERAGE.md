# Verification coverage

| Scope | Evidence entry |
|---|---|
| F001 tool parameters/results/association | tests/unit/test_tool_results.py, test_tool_validation.py; tool/chat regression |
| F002 contract/Git/workspace/scope | tasks/spec, repository tests; parallel scripted repair |
| F003 SQLite/transaction/lease/cancel/recovery | state/lease tests; bounded writers and contenders; Docker recovery |
| F004 policy/approval/protected/extension boundaries | policy/dispatcher tests; rejected operation and Docker scope tests |
| F005 event/redaction/artifact/report | evidence tests; truncation/export load; corrupt-proof rejection |
| F006 request/Token/round/time/context | model client/retry/budget/fault tests; local HTTP service |
| F007 Docker/isolation/cleanup | designated required-Docker CI; exact owned-resource checks |
| F008 baseline/patch/fixed tests/verdict | baseline/integrity/negative/patch tests; independent reports |
| F009 evaluation protocol | admission denominator/freeze/recompute tests; scripted smoke |
| F010 Skills | discovery/hash/loading/injection and installed-wheel checks |
| F011 Python index/RepoMap | source/hash/ignore/invalidation/budget tests; 200-file synthetic load |
| F012 Memory | proposal/confirmation/revision/filter/TTL tests; 500-entry load; Docker context |
| Upstream chat/MCP/Hooks/subagent/session | inherited regression and final 194-case focus; not default controlled assembly |

The [canonical index](../development/task_index.md) retains all 74 subtask identities and original receipts. Coverage means a verification entry exists, not that every mechanism is observable through a separate CLI or independently proven by a model response. See [actual results and limits](TEST_VERIFICATION.md).
