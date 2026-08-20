"""selfheal f1 drift-locks (design §3-J): gitignore guard, invisible-Unicode
scanner, settings/hooks owner-sha lock."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Iterator
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files
from tooling.selfheal.engine.batteries import load_manifest, load_uncovered
from tooling.selfheal.sanitize import InvisibleHit, find_invisible

#: U+FE0F, which may sit between an emoji and its joiner.
_VARIATION_SELECTOR = "️"

#: The owner-approved ZWJ sequences (2026-08-19), as (left, right) codepoint
#: pairs around the joiner. Deliberately NOT a Unicode-category test: `So`
#: also covers ™, ℗, ° and every other miscellaneous symbol, so a category
#: check would silently exempt a joiner between ANY two symbols (found by the
#: Post-work silent-failure review: `℗‍™` slipped through). A new legit emoji
#: sequence extends this set — with owner sign-off, as the guard's failure
#: message says.
_APPROVED_ZWJ_PAIRS = frozenset({("❤", "🔥"), ("👨", "💻"), ("🤷", "♂"), ("🤷", "♀")})


def _joins_two_emoji(text: str, hit: InvisibleHit) -> bool:
    """Is this U+200D the glue INSIDE one approved emoji, not hidden text?

    Owner sign-off 2026-08-19, as the guard's own failure message requires.
    f7b moved Telegram's official reaction list into the estate, and four of
    those emoji are ZWJ sequences — ❤‍🔥, 👨‍💻, 🤷‍♂, 🤷‍♀. Stripping the joiner
    would silently corrupt the data (❤‍🔥 becomes two separate emoji, 🤷‍♂ loses
    its gender), so the list would stop matching what Telegram actually
    accepts.

    The carve-out is narrow BY CONSTRUCTION and cannot re-open the hole this
    guard exists for: only U+200D qualifies, only when the characters flanking
    it (skipping a variation selector) are one of the approved pairs above.
    `hello‍world` is still caught — proven by the control in the test below.
    The DB-write sanitizer (`strip_invisible`) is deliberately NOT touched: it
    still removes every invisible codepoint on the way into the database.
    """
    if hit.codepoint != "U+200D":
        return False
    before = text[: hit.offset].rstrip(_VARIATION_SELECTOR)
    after = text[hit.offset + 1 :].lstrip(_VARIATION_SELECTOR)
    if not before or not after:
        return False
    return (before[-1], after[0]) in _APPROVED_ZWJ_PAIRS


def test_compact_snapshots_dir_is_gitignored_and_untracked() -> None:
    gitignore = (_REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "docs/compact-snapshots/" in gitignore.splitlines()
    assert "tooling/selfheal/backups/" in gitignore.splitlines()
    for guarded_dir in ("docs/compact-snapshots", "tooling/selfheal/backups"):
        tracked = subprocess.run(
            ["git", "ls-files", guarded_dir],
            cwd=_REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        assert tracked == "", f"tracked files under {guarded_dir}: {tracked}"


def test_estate_has_no_invisible_unicode(tmp_path: Path) -> None:
    # Non-vacuity: the detector fires on a poisoned synthetic file.
    poisoned = tmp_path / "x.md"
    poisoned.write_text("hello​world", encoding="utf-8")
    assert find_invisible(poisoned.read_text(encoding="utf-8"))

    # CONTROL for the emoji carve-out below: a joiner between two LETTERS is
    # still a finding, a joiner inside one emoji is not. Without this pair the
    # carve-out could quietly widen into "ignore U+200D everywhere".
    hidden = "hello‍world"
    assert not _joins_two_emoji(hidden, find_invisible(hidden)[0])
    inside = "❤‍🔥"
    assert _joins_two_emoji(inside, find_invisible(inside)[0])
    # Mutation controls (Post-work): BOTH sides must form an approved pair,
    # not just one; a joiner at the text's edge has no "inside"; a variation
    # selector between the emoji and its joiner (❤️‍🔥) is skipped, not
    # disqualifying; and two symbols OUTSIDE the approved pairs (℗‍™ — both
    # category So) are still a finding, so the allowlist cannot silently
    # relax back into a category check.
    one_sided = "a‍🔥"
    assert not _joins_two_emoji(one_sided, find_invisible(one_sided)[0])
    edge = "‍🔥"
    assert not _joins_two_emoji(edge, find_invisible(edge)[0])
    styled = "❤️‍🔥"
    assert _joins_two_emoji(styled, find_invisible(styled)[0])
    foreign_symbols = "℗‍™"
    assert not _joins_two_emoji(foreign_symbols, find_invisible(foreign_symbols)[0])

    # Root CLAUDE.md is a registered BRAIN artifact (seed_estate) yet lives
    # outside the walked areas — scan it explicitly.
    estate_files = [_REPO_ROOT / "CLAUDE.md"]
    for area in (".claude", "ai"):
        estate_files.extend(iter_repo_files(under=area))

    offenders: list[str] = []
    for path in estate_files:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binary or unreadable — not an instruction file
        hits = [h for h in find_invisible(text) if not _joins_two_emoji(text, h)]
        if hits:
            offenders.append(f"{path}: {sorted({h.codepoint for h in hits})}")
    assert offenders == [], (
        "invisible/trick Unicode inside the instruction estate (D29-C2) — "
        "strip it or, for a PROVEN-legit emoji ZWJ sequence, extend the "
        f"sanitize allowlist with owner sign-off: {offenders}"
    )


#: Any text that is neither an emoji (So excluded) nor an invisible codepoint
#: itself (Cf, Cs excluded) — the property below must stay a finding no
#: matter what such text is.
_NON_EMOJI_TEXT = st.text(
    alphabet=st.characters(exclude_categories=("So", "Cf", "Cs")), max_size=5
)


@given(before=_NON_EMOJI_TEXT, after=_NON_EMOJI_TEXT)
def test_a_joiner_not_between_two_emoji_is_never_carved_out(
    before: str, after: str
) -> None:
    """PROPERTY: the carve-out needs an APPROVED emoji pair around U+200D.

    Whatever non-emoji text surrounds the joiner — letters, digits,
    punctuation, marks, or nothing at all — the hit stays a finding. This is
    the safety half of the owner's 2026-08-19 sign-off: the carve-out may
    never widen into "ignore U+200D near anything". (The other half — two
    symbols outside the approved pairs — is the `℗‍™` control above.)
    """
    text = before + "‍" + after
    zwj_hits = [h for h in find_invisible(text) if h.codepoint == "U+200D"]
    assert zwj_hits
    assert not any(_joins_two_emoji(text, h) for h in zwj_hits)


def _config_map() -> dict[str, str]:
    """The governed set as {repo-relative path: sha256 of its bytes}.

    Python twin of `.claude/hooks/lib-config-sha.sh` — two implementations,
    one contract. PER FILE since 2026-08-16: one aggregate digest could not
    say WHICH file moved, so the only available repair was "re-stamp
    everything", and that is how an unrelated edit to settings.local.json got
    blessed by a re-stamp that belonged to a different repair.
    """
    import hashlib

    files = [
        _REPO_ROOT / ".claude/settings.json",
        _REPO_ROOT / ".claude/settings.local.json",
        *iter_repo_files(suffix=".sh", under=".claude/hooks"),
    ]
    return {
        path.relative_to(_REPO_ROOT).as_posix(): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in sorted(set(files))
        if path.is_file()
    }


def _parse_manifest(text: str) -> dict[str, str]:
    """`sha256sum` lines -> {path: sha}; a legacy aggregate line yields {}."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        digest, sep, path = line.partition("  ")
        if sep and path.strip():
            out[path.strip()] = digest.strip()
    return out


def test_settings_and_hooks_match_owner_approved_sha() -> None:
    stamped = _parse_manifest(
        (_REPO_ROOT / ".claude/approved-config.sha256").read_text(encoding="utf-8")
    )
    assert stamped, (
        ".claude/approved-config.sha256 is empty or still in the OLD "
        "aggregate-digest shape (one hash, no paths) — regenerate it: "
        "bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256"
    )
    current = _config_map()
    drifted = sorted(
        path
        for path in stamped.keys() | current.keys()
        if stamped.get(path) != current.get(path)
    )
    assert not drifted, (
        "settings.json / settings.local.json / hooks changed without the "
        f"owner's approval stamp (D29-C1). Drifted paths: {drifted}. If the "
        "owner just approved these: regenerate — bash "
        ".claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256. "
        "(_config_map here is a deliberate Python twin of that lib: two "
        "implementations, one contract.)"
    )


# The ф4 file deaths (design §I): each name below is an accumulator or script
# that DIED into the selfheal DB. A live reference to one is a broken
# instruction — the estate must never point at a file that is gone.
_DEAD = (
    "process-observations.md",
    "retro-reports",
    "skill-scoreboard.md",
    "retro_speed_mine.py",
    "process_retro_weekly.sh",
)

# docs/development/** is EXEMT by design: plans, hand-offs and ledgers are
# EPHEMERAL cycle artifacts that legitimately narrate what was deleted.
_SCANNED_DIRS = (".claude", "tooling", "scripts", "tests", "db")


def _iter_estate_text() -> Iterator[tuple[Path, str]]:
    """Shared sweep for the estate drift-locks below: yields (relative-path,
    text) for every readable file under `_SCANNED_DIRS` + root `CLAUDE.md`,
    skipping this test file itself and the ephemeral `docs/development/**`
    cycle artifacts. iter_repo_files (git's own file list) — never a raw
    rglob: a raw walk also scans a leftover reviewer worktree copy and
    phantom-REDs.
    """
    this_file = Path(__file__).resolve()
    for path in iter_repo_files():
        relative = path.relative_to(_REPO_ROOT)
        if path.resolve() == this_file:
            continue
        if relative.parts[0] == "docs" and relative.parts[1:2] == ("development",):
            continue  # ephemeral cycle artifacts legitimately narrate deletions
        if relative.parts[0] not in (*_SCANNED_DIRS, "CLAUDE.md"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        yield relative, text


def test_no_references_to_dead_accumulators() -> None:
    offenders: list[str] = []
    scanned = 0
    for relative, text in _iter_estate_text():
        scanned += 1
        for name in _DEAD:
            if name in text:
                offenders.append(f"{relative} -> {name}")
    # Non-vacuity: a filter bug that scans nothing must fail, not pass.
    assert scanned > 100, f"the sweep only reached {scanned} files"
    assert offenders == [], "references to dead accumulators:\n" + "\n".join(offenders)


# f5 zero-broken-links guard (design §I precedent, hand-off gotcha: extend this
# file, never a second mechanism). Each string is a citation form of a
# CLAUDE.md section that f5 moved or killed — a live hit is a broken pointer.
_DEAD_CLAUDE_ANCHORS = (
    "CLAUDE.md «Claude budget»",
    "CLAUDE.md «owner-governed»",
    "CLAUDE.md «Propose improvements»",
    "CLAUDE.md «Agent model tiers»",
    "until the ф5 rewrite",
    # Was the bare phrase "During development" until 2026-08-19. That is
    # ordinary English, not a citation: f7b moved a Lua example whose comment
    # reads `-- During development: return debug info alongside result`, and
    # the guard fired on it. A false-firing gate is a defective gate
    # (`selfheal.md` ruler §7), and the anchor now carries the same citation
    # shape as the four above, which is what the list's own comment promises.
    "CLAUDE.md «During development»",
    "door revisited at the ф5",
)


def test_no_stale_claude_md_citations() -> None:
    offenders: list[str] = []
    scanned = 0
    for relative, text in _iter_estate_text():
        scanned += 1
        # Citations write the filename both bare and as `CLAUDE.md` — strip the
        # backticks so ONE anchor form catches both spellings.
        text = text.replace("`", "")
        for anchor in _DEAD_CLAUDE_ANCHORS:
            if anchor in text:
                offenders.append(f"{relative} -> {anchor}")
    assert scanned > 100, f"the sweep only reached {scanned} files"
    assert offenders == [], "stale CLAUDE.md citations:\n" + "\n".join(offenders)


def test_claude_md_rewrite_shape() -> None:
    text = (_REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert len(lines) <= 60, (
        f"CLAUDE.md is {len(lines)} lines — the f5 cap is 60 (design D4: "
        "principles only; move detail to rules/skills)"
    )
    for required in (
        "# Clinic Bot",
        "## Self-heal order",
        "# Compact instructions",
        ".claude/rules/selfheal.md",
    ):
        assert required in text, f"required CLAUDE.md block missing: {required}"


def test_breaker_scope_is_stated() -> None:
    """The `doors` breaker must SAY what it binds.

    fix-1 Execute stopped on a permitted one-line rules edit and cost an owner
    hour, because three of our own sources disagreed: the doors table said
    `.claude/rules/*` is OPEN, the breaker said «as if every door were shut»
    without naming its scope, and process.md still called rules READ-ONLY.
    This guard keeps the scope statement — and process.md's agreement with the
    doors table — from silently rotting back (repair 146).
    """
    selfheal = (_REPO_ROOT / ".claude/rules/selfheal.md").read_text(encoding="utf-8")
    assert "the breaker binds REPAIRS, never the dev cycle" in selfheal, (
        "selfheal.md lost the breaker SCOPE statement — a closed breaker again "
        "reads as blocking a cycle stage's own approved deliverable"
    )

    process = (_REPO_ROOT / ".claude/rules/process.md").read_text(encoding="utf-8")
    assert ".claude/rules/*` and root `CLAUDE.md` are OPEN to the cycle" in process, (
        "process.md no longer agrees with the doors table — the READ-ONLY "
        "wording is what made the cycle ask permission for a permitted edit"
    )
    # settings.json is the door that stays shut FOREVER and must still say so.
    # (The hooks half of this sentence moved to battery-gated at f5a; the
    # separate six-site guard below pins that wording.)
    assert "`.claude/settings.json` is READ-ONLY" in process


def test_owner_approval_is_not_a_harden_pipeline_bypass() -> None:
    """Approval of WHAT to change must never read as approval to skip the HOW.

    2026-07-25: a session held a live owner «yes» for a dev-execute skill edit,
    went straight to Edit without the harden pipeline, was blocked by
    require-harden-marker.sh, then hand-wrote the marker through the gate's
    «Owner-authorized restructure» line — for a plain content edit. The gate
    worked; what was missing was the wording that forbids the rationalization.
    This guard keeps that prohibition, and its named contract, from rotting out
    of the skill the tempted session is reading (repair 171).
    """
    # Line breaks are cosmetic: match on collapsed whitespace so a reflow of the
    # paragraph never reds this guard (a false-firing gate is itself a defect).
    skill = " ".join(
        (_REPO_ROOT / ".claude/skills/harden-skill/SKILL.md")
        .read_text(encoding="utf-8")
        .split()
    )
    assert "Owner approval covers WHAT, never HOW" in skill, (
        "harden-skill lost the approval-is-not-a-bypass prohibition — a live "
        "owner «yes» again reads as permission to skip the pipeline"
    )
    # The prohibition is worthless if it does not name what still gates the edit.
    contract = "the marker, the guard test and the own commit STILL gate the edit"
    assert contract in skill, (
        "the prohibition no longer names the contract an approval does NOT "
        "waive (marker + guard test + own commit)"
    )
    # The specific loophole the tempted session reached for must stay closed.
    assert "is a forged marker" in skill, (
        "harden-skill no longer closes the «Owner-authorized restructure» "
        "loophole for content edits"
    )


def test_hand_off_integrity_says_settled_is_not_verified() -> None:
    """dev-hand-off's half of retro 2026-07-18 §2 «settled != verified».

    dev-plan §6 GROUND-TRUTH already pins that an uncited fact must not read
    as proven; a LOCKED hand-off entry (an external-API limit, a keying
    identity) or a carried-over residual/GOTCHA/test-debt line is the SAME
    failure shape one file over — a false 48h delete cap sat inside a LOCKED
    block uncited and was believed for a whole phase, and a stale carried
    test-debt item was copied forward unchanged and read as current. This
    guard keeps dev-hand-off's Integrity rules from losing that half again
    (repair 307).
    """
    skill = (_REPO_ROOT / ".claude/skills/dev-hand-off/SKILL.md").read_text(
        encoding="utf-8"
    )

    assert "SETTLED != VERIFIED" in skill, (
        "dev-hand-off lost the settled != verified rule — a LOCKED fact or a "
        "carried-over item can again read as proven with no cited source"
    )
    assert "LOCKED protects a DECISION, never an unproven FACT" in skill, (
        "the LOCKED-vs-FACT distinction dropped out of the rule"
    )
    assert '"claim — verify at Design"' in skill, (
        "the uncited-fact tag lost its exact wording — it must stay "
        'grep-matchable as "claim — verify at Design"'
    )
    assert (
        "CARRIED-OVER item" in skill and "re-verify it at the moment it is" in skill
    ), (
        "the carried-over-item half (residual/NOT DONE/GOTCHA/test-debt) is "
        "missing — a stale item could again be copied forward unchanged"
    )

    # The Final self-check list must also point at the new rule, or a session
    # can satisfy items 1-6 and still ship an uncited LOCKED/carried claim.
    checklist = skill[skill.index("## Final self-check") : skill.index("## Not here")]
    assert "7." in checklist and "claim — verify at Design" in checklist, (
        "the Final self-check list has no item 7 pointing at SETTLED != VERIFIED"
    )
    assert "items 1–2 and 4–7" in checklist, (
        "the closing line still stops at item 6 — it must cover the new item 7 too"
    )


def test_design_self_review_reads_signatures_against_consuming_prose() -> None:
    """dev-design's half of retro 2026-07-18 §5 (repair 322).

    §5 named TWO artifacts. The self-review compares SECTIONS for
    contradictions, but a §4 item contradicts ITSELF when its typed signature
    omits what its own behaviour prose depends on — case AE: a design typed
    `TopicBatchRunner → Awaitable[None]` while its prose two bullets later
    required the runner to report posted/silent/discarded. The generic
    "contradictions between sections" line does not reach inside one section,
    so the defect passed self-review and Plan inherited it — and the mocked
    unit tests Plan writes pass under either half.

    Pins the SUBSTANCE, not a keyword: the check must live inside §10, must
    order the author to re-read every typed signature against the prose that
    CONSUMES it, and must state that a return/field the prose depends on
    belongs in the signature.
    """
    skill = (_REPO_ROOT / ".claude/skills/dev-design/SKILL.md").read_text(
        encoding="utf-8"
    )

    # Anywhere in the file is not enough — a self-review check the author never
    # reaches while self-reviewing is documentation, not a gate.
    start = skill.index("## 10. Self-review")
    section = " ".join(skill[start : skill.index("## 11. Finish")].split())

    assert "SIGNATURE-VS-PROSE" in section, (
        "dev-design §10 lost the signature-vs-prose check — a design whose "
        "signature omits a return its own prose depends on passes self-review "
        "again, and Plan inherits the contradiction"
    )
    assert "Re-read EVERY typed signature" in section, (
        "the check no longer orders the author to re-read EVERY typed "
        "signature — a spot-check leaves the omitted return unfound"
    )
    assert "behaviour prose that CONSUMES it" in section, (
        "the check lost what a signature is read AGAINST: the behaviour prose "
        "consuming it. Read against nothing, it is a restatement of the "
        "generic between-sections line"
    )
    assert (
        "A return the prose depends on but the signature omits" in section
        and "a field the prose reads that the shape never declares" in section
    ), (
        "the check no longer names the defect it catches (a depended-on return "
        "or field missing from the signature) — without it the reader cannot "
        "tell what a failing pair looks like"
    )
    assert "widen the signature here, or drop the prose's dependency" in section, (
        "the check no longer says how to RESOLVE a mismatch — leaving both "
        "halves standing is the failure it exists to prevent"
    )


def _battery_coverage_universe() -> set[str]:
    """Wired(settings.json) UNION delegated(referenced by another hook).

    The SAME two-part definition test_hook_wiring_drift.py already uses for
    "wired": a shared `lib-*.sh` is never registered in settings.json, but it
    is reached from a hook that is, so a defect in it is just as live.
    """
    from tests.test_hook_wiring_drift import _registered_hook_names

    universe = {f".claude/hooks/{name}" for name in _registered_hook_names()}
    hook_files = list(iter_repo_files(suffix=".sh", under=".claude/hooks"))
    corpus = [
        p
        for p in iter_repo_files(under=".claude")
        if p.suffix in {".sh", ".md", ".json"}
    ]
    for hook in hook_files:
        referenced = any(
            hook.name in p.read_text(encoding="utf-8", errors="ignore")
            for p in corpus
            if p != hook
        )
        if referenced:
            universe.add(f".claude/hooks/{hook.name}")
    return universe


def test_every_wired_hook_has_a_battery_or_is_allowlisted() -> None:
    """A hook the machine may repair needs a judge, or its door stays shut.

    Coverage is many-to-one (battery-c alone covers eight hooks), so the
    manifest — not a filename convention — is the ground truth. A NEWLY wired
    hook with no battery goes red HERE, at the next test run, instead of
    quietly becoming unrepairable and unguarded (design G8).
    """
    manifest = load_manifest(_REPO_ROOT)
    uncovered = set(load_uncovered(_REPO_ROOT))
    universe = _battery_coverage_universe()

    missing = sorted(universe - set(manifest) - uncovered)
    assert missing == [], (
        "a wired hook has neither a battery nor an allowlist row — give it a "
        "battery, or add it to manifest.json's `uncovered` (which is "
        "shrink-only):\n" + "\n".join(missing)
    )
    # SHRINK-ONLY, and it has reached zero: every wired hook now has a
    # battery, so the allowlist can never grow again (T12).
    assert sorted(uncovered) == [], (
        "every wired hook has a battery — `uncovered` is shrink-only and is "
        "now EMPTY; a new hook gets a battery, not an allowlist row:\n"
        + "\n".join(sorted(uncovered))
    )
    # The allowlist may never name something outside the coverage universe:
    # a stale row would hide a hook that has since been unwired or renamed.
    stale = sorted(uncovered - universe)
    assert stale == [], (
        "manifest.json `uncovered` names a hook that is not wired:\n" + "\n".join(stale)
    )


_SHADOW_MARKER = "# hook-shadow dispatch (selfheal-hook-shadow; drift-locked"


def _manifest_entries() -> dict[str, dict[str, object]]:
    raw = json.loads(
        (_REPO_ROOT / "tooling/selfheal/batteries/manifest.json").read_text(
            encoding="utf-8"
        )
    )
    return dict(raw["batteries"])


def test_every_shadow_hook_carries_the_dispatch_stanza() -> None:
    """A `shadow: true` hook with no stanza never runs its candidate.

    Design §4.2 grill 7 (stanza rot): the manifest flag is the ground truth of
    which hooks the ladder may shadow, so a hook that claims the flag and lacks
    the marker is a silently dead shadow — the engine's install-time refusal
    would catch it later, this catches it now.
    """
    entries = _manifest_entries()
    flagged = sorted(p for p, e in entries.items() if e.get("shadow"))
    assert len(flagged) == 12, f"the decision-hook set moved: {flagged}"
    missing = [
        path
        for path in flagged
        if _SHADOW_MARKER not in (_REPO_ROOT / path).read_text(encoding="utf-8")
    ]
    assert missing == [], (
        "a `shadow: true` hook has no dispatch stanza — its candidate would "
        "never run:\n" + "\n".join(missing)
    )


def test_every_manifest_entry_declares_its_shadow_flag() -> None:
    """No entry may be silent about it — an absent flag reads as false and
    would quietly make a decision hook unshadowable."""
    silent = sorted(p for p, e in _manifest_entries().items() if "shadow" not in e)
    assert silent == [], "manifest entries with no `shadow` flag:\n" + "\n".join(silent)


#: Every place the estate states the HOOKS door's verdict. They drifted apart
#: once already (repair 146 cost the owner an hour), so they are pinned here.
_HOOKS_DOOR_SITES = (
    ".claude/rules/selfheal.md",
    ".claude/rules/process.md",
    "CLAUDE.md",
    ".claude/skills/harden-skill/SKILL.md",
    ".claude/skills/harden-skill/hooks.md",
    ".claude/skills/harden-skill/gates.md",
)


def test_hooks_door_prose_agrees_across_all_six_sites() -> None:
    """One door, one verdict, six files.

    f5a opened the hooks door BEHIND ITS BATTERY. A site still calling it the
    owner's button would send a session (or the machine) to ask for a click
    that is no longer required — the exact shape of repair 146.
    """
    missing = [
        site
        for site in _HOOKS_DOOR_SITES
        if "battery-gated" not in (_REPO_ROOT / site).read_text(encoding="utf-8")
    ]
    assert missing == [], (
        "these sites never say the hooks door is battery-gated:\n" + "\n".join(missing)
    )


def test_settings_json_stays_the_owner_button_everywhere() -> None:
    """The door that must NEVER open: it is the roster of active hooks.

    A machine that can strike a guard off the roster defeats every battery,
    because there is no guard left to examine.
    """
    for site in (".claude/rules/selfheal.md", ".claude/rules/process.md", "CLAUDE.md"):
        text = (_REPO_ROOT / site).read_text(encoding="utf-8")
        assert "settings.json" in text, f"{site} stopped naming settings.json"
        assert "CLOSED FOREVER" in text or "owner" in text, (
            f"{site} no longer marks settings.json as the owner's alone"
        )


def test_doors_table_matches_the_state_keys() -> None:
    """The prose table and the `state` keys are ONE map, not two.

    G6: the table said open while `state` said closed, and sessions and the
    engine disagreed about the same door.
    """
    from tooling.selfheal.engine.interlocks import DOOR_KEYS

    text = (_REPO_ROOT / ".claude/rules/selfheal.md").read_text(encoding="utf-8")
    table = text[text.index("## Doors") : text.index("## Circuit breaker")]
    missing = [key for key in DOOR_KEYS if key not in table]
    assert missing == [], (
        "the doors table names no row for these state keys — the rule and the "
        "engine would disagree about a door:\n" + "\n".join(missing)
    )


def _process_rule() -> str:
    return (_REPO_ROOT / ".claude/rules/process.md").read_text(encoding="utf-8")


def test_session_start_reads_the_missing_selfheal_line_as_absent_hooks() -> None:
    """A topology fact no battery can see (repair 258, retro of 113 + 138).

    A session launched from `/root` instead of `/root/clinic-bot` registers NO
    repo hooks: write-gate, rules-gate, ledger gates and the `selfheal:` line
    are all silently absent, and a whole Execute stage ran ungated because
    nothing LOOKED broken. process.md's session-START sequence must therefore
    name the missing line as the SYMPTOM, the wrong cwd as the CAUSE, and the
    relaunch from the repo root as the ACTION — before any gated work.
    """
    text = _process_rule()
    start = text.index("## At session START")
    step0 = text[start : text.index("\n1. ", start)]

    for token, why in (
        ("selfheal: doors=", "the printed line the session must look for"),
        ("/root/clinic-bot", "the directory to relaunch from"),
        ("/root`", "the wrong launch directory that causes it"),
        ("$CLAUDE_PROJECT_DIR", "why the hooks never registered"),
    ):
        assert token in step0, (
            f"session-START step 0 no longer names {why} ({token!r}) — the "
            "wrong-cwd session cannot recognise its own ungated state"
        )
    assert "hooks" in step0 and "NOT registered" in step0
    # The check must come FIRST: it is the precondition for every gated step.
    assert step0.index("selfheal: doors=") < text.index("Open the phase hand-off")


def test_process_context_hooks_require_a_live_fire_probe() -> None:
    """The second topology fact of repair 258.

    The checkout-claim gate passed 27 green battery scenarios and still failed
    live twice: `$PPID` was an ephemeral wrapper and a cmdline substring
    false-matched the hook's own `.claude/hooks` path. A scenario battery fakes
    exactly the process context such a hook reads, so for that hook class the
    battery is necessary and never sufficient — one live-fire probe on the real
    topology is required in the same change, and harden-skill's battery section
    is explicitly bound by it.
    """
    text = _process_rule()
    assert "LIVE-FIRE probe" in text, (
        "process.md lost the live-fire requirement — a process-context hook is "
        "again 'proven' by battery scenarios alone"
    )
    section = text[text.index("**LIVE-FIRE probe") :]
    section = section[: section.index("\n- ")] if "\n- " in section else section

    for token, why in (
        ("$PPID", "the process-context read that battery scenarios fake"),
        ("cmdline", "the second read of the same class"),
        ("harden-skill", "the battery section this requirement binds"),
        ("hooks.md", "where that battery is defined"),
        ("checkout-claim", "the live evidence"),
        ("27", "how many green scenarios still missed it"),
    ):
        assert token in section, (
            f"the live-fire rule no longer names {why} ({token!r}) — without it "
            "the requirement reads as optional advice"
        )
    assert "NOT DONE" in section, (
        "the live-fire rule stopped stating the verdict for a repair that skips "
        "the probe — an unenforced promise"
    )


def test_the_live_fire_rule_names_the_shadow_ladder_for_machine_repairs() -> None:
    """The ladder IS the mechanized live-fire for a MACHINE hook repair — and
    the scenario battery stays NECESSARY, never sufficient, for both hands.
    Without this the paragraph could rot back to «battery only», which is the
    wall that parked every hook repair (repairs 457/719/776)."""
    text = _process_rule()
    section = text[text.index("**LIVE-FIRE probe") :]
    section = section[: section.index("\n- ")] if "\n- " in section else section
    for token in ("shadow ladder", "MACHINE", "events log", "NECESSARY"):
        assert token in section, f"the live-fire rule no longer names {token!r}"


def test_the_wording_reader_exception_covers_skill_and_command_edits() -> None:
    """The closed EXCEPTIONS list must not forbid the obvious read (repair 973).

    selfheal.md's doors table makes a fresh zero-context WORDING READER
    MANDATORY for every `.claude/rules/*` and root `CLAUDE.md` edit, the
    typo-class edit included. process.md then enumerated that reader as one of
    three exceptions to the subagent ban and declared the list closed — «a
    dispatch not named there is forbidden by omission» — so dispatching the
    SAME reader for a SKILL edit was forbidden by omission while being
    obviously the same need (found 2026-08-06 at a dev-plan Plan stage). The
    exception is written wide here; this guard keeps it wide, and keeps the
    rules + `CLAUDE.md` half MANDATORY, so neither half rots back.
    """
    bullet = _process_rule()
    bullet = bullet[bullet.index("- Subagents FORBIDDEN") :]
    # Line breaks are cosmetic: match on collapsed whitespace so a reflow of
    # the paragraph never reds this guard (a false-firing gate is a defect).
    flat = " ".join(bullet.split())

    for token, why in (
        ("WORDING READER", "the reader the exception names"),
        ("ANY estate-text edit", "the widened scope - no longer rules-only"),
        ("a skill", "the file class that used to be forbidden by omission"),
        ("command file", "the second such file class"),
        ("PERMITTED", "the skill/command half - allowed, never required"),
        ("MANDATORY", "the rules + CLAUDE.md half stays required"),
        (".claude/rules/selfheal.md", "the doors table that owns that half"),
        (
            "never forbidden by omission",
            "the closed-list sentence's own qualification, without which the "
            "widened exception is read back as closed against skill edits",
        ),
    ):
        assert token in flat, (
            f"the subagent bullet no longer names {why} ({token!r}) - a stage "
            "editing a skill is again forbidden by omission from asking the "
            "wording reader's one question"
        )
    # The other two exceptions are untouched by this widening and stay named.
    for other in ("RESEARCH agents at Design", "/pr-review-toolkit:review-pr"):
        assert other in flat, f"the exceptions list lost {other!r}"


_SESSION_START = ".claude/hooks/session-start.sh"


def test_session_start_numbers_line_survives_a_null_doors_value() -> None:
    """repair 381: a NULL doors value must not misparse the numbers line.

    `doors` is the only NULLABLE field of the tuple, and psql renders NULL with
    whatever `\\pset null` holds — psqlrc IS sourced (the hook passes no -X). A
    null display carrying the '|' separator therefore splits into TWO fields,
    and `read` — which fills DOORS/OPEN/FIXED positionally from the left —
    shifts every later field. Measured on a real Postgres whose `state` has no
    doors row, with `\\pset null 'n|a'`: the pre-fix hook printed
    `doors=n open=a unreported-fixed=2|1` — free text where D27.3 allows only
    numbers, and both counts wrong.

    Two halves, both pinned here: the SQL never hands psql a NULL to render,
    and the parse site accepts each field only in its own shape.
    """
    hook = (_REPO_ROOT / _SESSION_START).read_text(encoding="utf-8")

    # Half 1 — the doors field carries a quoted literal instead of NULL, so
    # psql's null renderer is never reached for it.
    assert "coalesce((SELECT value FROM state WHERE key='doors'), '?')" in hook, (
        "the doors sub-select no longer coalesces to a quoted literal — a NULL "
        "doors value would reach psql's `\\pset null` rendering again"
    )

    # Half 2 — the parse site (the prescribed session-start.sh:12 area) refuses
    # any field that is not shaped like what it names.
    for shape in (
        '[[ "$DOORS" =~ ^[a-z_]+$ ]] || DOORS=""',
        '[[ "$OPEN"  =~ ^[0-9]+$ ]] || OPEN=""',
        '[[ "$FIXED" =~ ^[0-9]+$ ]] || FIXED=""',
    ):
        assert shape in hook, (
            f"the numbers-line parse site dropped its shape check: {shape} — a "
            "shifted field would print as a number again"
        )


def test_session_start_prints_placeholders_when_the_tuple_is_shifted() -> None:
    """The behavioural half: feed the hook the exact pre-fix RED bytes.

    A stub psql replays `n|a|19|31` — what the live tuple looked like when a
    NULL doors value rendered through a '|'-bearing null display. Whatever the
    hook prints, the numbers line must stay numbers-only (D27.3): no free text
    may ride in on a shifted field.
    """
    import re
    import shutil
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        stub_dir = Path(tmp) / "bin"
        stub_dir.mkdir()
        for name in ("bash", "date"):
            found = shutil.which(name)
            assert found, f"{name} missing from PATH"
            (stub_dir / name).symlink_to(found)
        # Answers by CONTENT, like battery-c §23: an identical reply to every
        # call would make the pending-run lookup fake a pending report.
        (stub_dir / "psql").write_text(
            '#!/bin/bash\ncase "$*" in\n'
            "  *report_pending_run*) printf '' ;;\n"
            "  *)                    printf 'n|a|19|31\\n' ;;\n"
            "esac\n",
            encoding="utf-8",
        )
        (stub_dir / "psql").chmod(0o755)

        out = subprocess.run(
            ["bash", str(_REPO_ROOT / _SESSION_START)],
            capture_output=True,
            text=True,
            env={"PATH": str(stub_dir)},
            check=True,
        ).stdout

    line = next(x for x in out.splitlines() if x.startswith("selfheal: doors="))
    assert re.fullmatch(
        r"selfheal: doors=(\?|[a-z_]+) open=\d+ unreported-fixed=\d+", line
    ), f"a shifted tuple leaked non-numbers into the numbers line: {line!r}"


def test_the_report_rule_promises_the_catch_up_set_in_full() -> None:
    """Owner ruling 2026-08-11 («Б»): the catch-up is rendered row by row.

    A later session meeting a 70-line report will be tempted to summarize it;
    the rule must forbid that in words, or the owner silently loses the
    outcomes this phase exists to hand him.
    """
    raw = (_REPO_ROOT / ".claude/rules/selfheal.md").read_text(encoding="utf-8")
    # Whitespace-normalised: a re-wrap of the prose must never silently drop a
    # promise this guard is the only proof of.
    text = " ".join(raw.split())

    assert "every unreported row" in text.lower()
    assert "never collapsed into a counter" in text
    assert "test_mark_report_shown_stamps_and_clears_atomically" in text


def test_breaker_leg_b_numbers_match_the_code() -> None:
    """Drift-locked BOTH ways: the rule cannot state a number code lacks."""
    from tooling.selfheal.retro import (
        BREAKER_QUALITY_FAILURES_7D,
        FRESHNESS_ROT_CLASSES,
        RECURRENCE_UNRELIABLE_CLASSES,
    )

    text = (_REPO_ROOT / ".claude/rules/selfheal.md").read_text(encoding="utf-8")

    assert f"≥{BREAKER_QUALITY_FAILURES_7D}" in text
    assert "breaker_leg_b" in text
    for name in sorted(FRESHNESS_ROT_CLASSES | RECURRENCE_UNRELIABLE_CLASSES):
        assert name in text, f"the rule does not name the carve-out class {name}"


def test_the_breaker_has_exactly_one_leg() -> None:
    """The two retired legs stay retired — in the code AND in the rule.

    Both were built to catch a broken judge and neither ever did: the planted
    decoy passed 8 runs without catching one while four of its "fake" defects
    were real, and the judge canary shut the doors three times, every time on
    a verdict that was correct. The owner retired both on 2026-08-17. This
    guard is what makes that decision cost something to undo: a module or a
    rule sentence that quietly brings a second leg back goes red here first.
    """
    engine = _REPO_ROOT / "tooling/selfheal/engine"

    assert not (engine / "decoys.py").exists()
    assert not (engine / "judge_canary.py").exists()
    conductor = (engine / "conductor.py").read_text(encoding="utf-8")
    assert "judge_canary" not in conductor
    assert "plant_decoys" not in conductor

    text = (_REPO_ROOT / ".claude/rules/selfheal.md").read_text(encoding="utf-8")
    assert "It closes on ONE leg" in text
    # The retirement carries its reason, or the next reader rebuilds it.
    assert "RETIRED (owner 2026-08-17)" in text


def test_the_freshness_doctrine_is_stated_and_matches_the_fixer_classes() -> None:
    from tooling.selfheal.engine.launchers import FRESHNESS_CLASSES

    text = (_REPO_ROOT / ".claude/rules/selfheal.md").read_text(encoding="utf-8")

    assert "Reference freshness" in text
    for name in sorted(FRESHNESS_CLASSES):
        assert name in text


def test_the_timezone_registry_carries_the_selfheal_retry_clause() -> None:
    """`timezone.md`'s own law: a timezone change must touch the registry."""
    text = (_REPO_ROOT / ".claude/rules/timezone.md").read_text(encoding="utf-8")

    assert "systemd-run" in text and "Europe/Kyiv" in text
    assert "next_retry_at" in text


def test_the_owner_report_rule_reserves_phase_cutting_for_the_owner() -> None:
    """HOW findings are cut into phases is the owner's word, not the session's.

    2026-08-01: an acceptance session split his findings into FOUR backlog
    phases without asking; on 2026-08-03 he merged three back into one row
    («I did not order 4 phases, nobody asked me»). The rule must keep saying
    the split is a 🟡 decision-by-word row, and must keep naming what the
    session does meanwhile — propose BOTH shapes in one findings row, create at
    most ONE backlog row (repair 971).
    """
    text = (_REPO_ROOT / ".claude/rules/owner-report.md").read_text(encoding="utf-8")

    assert "🟡" in text and "decision-by-word" in text
    assert "may NEVER split findings into more than one backlog phase" in text, (
        "owner-report.md lost the rule that phase-cutting needs the owner's word"
    )
    assert "AT MOST ONE backlog row" in text, (
        "owner-report.md no longer says what the session does while it waits"
    )
    assert "the candidate split" in text and "single-phase" in text, (
        "the findings row must offer BOTH shapes — the split AND one phase"
    )
    # Sessions read this file whole; it stays short enough that they still do.
    assert len(text.splitlines()) <= 100
