# Dependency Injection (Dishka)
For Dishka API details, use Context7: `resolve-library-id` → `query-docs` for `dishka`.
## CRITICAL
1. **APP scope** — shared long-lived resources: `Settings`, `AsyncClient` (Supabase), HTTP clients
2. **REQUEST scope** — per-request: repositories, services; created and destroyed each request
3. **`auto_inject=True`** — use `FromDishka[ServiceType]` in handler signatures; never resolve manually
## HIGH
4. **`yield` for lifecycle** — resources needing cleanup (DB connections, HTTP sessions) use `yield` in provider
5. **Never `container.get()` in business code** — only in composition root (startup); use injection everywhere else
6. **Provider grouping** — `InfraProvider` (APP scope: Settings, Supabase client), `ServiceProvider` (REQUEST scope: repos + services)
## MEDIUM
7. **Test overrides** — create `TestProvider` that replaces real providers with in-memory implementations
8. **No circular providers** — if A needs B and B needs A, introduce a coordinator or split responsibilities
9. **Alias for Protocols** — `provide(ContactRepository, provides=ContactReader)` to bind Protocol to implementation
