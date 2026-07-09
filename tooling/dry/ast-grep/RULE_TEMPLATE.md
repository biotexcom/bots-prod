# Rule-authoring checklist (design §4.2 — every new blacklist rule)

One YAML rule = one «старое → новое» migration decision. Work through EVERY item —
each one closes a proven false-negative class.

- [ ] **(a) Both call shapes.** Write patterns WITHOUT `await` — `$X.f($$$A)`
  matches awaited AND bare calls (probed 2026-07-08). An awaited-only pattern
  silently misses the bare-call shape (the spike's `[Missing]` case).
- [ ] **(b) Relational rules:** consider `stopBy: end` — the default neighbour
  search stops early and silently under-matches nested nodes.
- [ ] **(c) Scope.** `files:` scope for where the rule applies + `ignores:` for the
  legal site(s) (the new component itself). Glob anchor (plan C13, probed): a file
  INSIDE the sgconfig projectDir (`tooling/dry/ast-grep/`) matches its
  projectDir-relative path; a file OUTSIDE it matches its CWD-relative path — so
  `apps/**`/`libs/**` globs need the repo-root CWD, pinned by `check.sh`; never run
  scans from elsewhere.
- [ ] **(d) `severity: error` mandatory.** Sole exception: `dry-canary`
  (warning + `files:` glob + output-grep check).
- [ ] **(e) ripgrep cross-audit.** Compare the raw-text hit count
  (`grep -rn "<method>" <scope>`) with the rule's hits; explain EVERY difference
  (a doc line, a def site, an ignored legal site…). Unexplained gap = FN trap.
- [ ] **(f) `invalid:` corpus from the REAL extraction git diff** — paste the
  actual replaced call sites, never invented examples.
- [ ] **(g) Same commit.** Rule file `rules/<id>.yml` + test
  `rule-tests/<id>-test.yml` ship in the SAME commit as the extraction they guard.
