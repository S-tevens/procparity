# Prototype limits

- Parity covers the executed inputs, PostgreSQL result rows, whole-table changes for fixture tables and exact SQLSTATE. It does not measure runtime performance, transaction isolation, production permissions, sequence state, or external effects.
- One PL/pgSQL routine per fixture. The import path accepts table, index, sequence and enum definitions and INSERT seeds. Test arguments support common scalar types and arrays. Procedures must run inside one transaction. Exact NUMERIC values can be supplied as JSON strings.
- Ordering is checked when the fixture marks it as part of the contract. Other result sets are compared as multisets that retain duplicate rows.
- Coverage comes from explicit `/* pp:branch_name */` markers at PL/pgSQL statement positions. The original is characterized without instrumentation. Instrumented cases contribute markers only when observable results match the original. Generated test purposes are visible for uninstrumented routines, with no coverage percentage.
- The mutation score reports surviving and killed operator changes. Equivalent mutations can survive. A score measures sensitivity of the current suite.
- Authored mode verifies the infrastructure and deliberately demonstrates specific baseline failures. Live mode is required to measure Gemini translation quality, latency, tokens and costs. Pricing depends on configured rates and actual provider billing.
- Built for a local workspace with public or synthetic fixtures, one API process and a dedicated disposable PostgreSQL server. The Docker setup adds Linux syscall restrictions for the Python worker. Native macOS runs use language, resource and broker restrictions. Hosting, shared workspace authentication, and additional SQL dialects are expansion work.
- A routine with too few distinct valid input values may have no independent Set B. Its evidence is still available. Acceptance requires both suites.
