"""Symbol extraction engine — the ONLY griffe import site (thin adapter).

Walks ``apps`` + ``libs`` with griffe and classifies every public symbol into
the index scope (every public func/method/class/const minus FSM/callback and
provider noise). A griffe swap touches
only this file (durability #6). Alias members are skipped FIRST — calling any
other predicate on an alias raises ``AliasResolutionError`` (probe-proven).
"""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import griffe

from tooling.dry.common.paths import SCAN_ROOTS as _SCAN_ROOTS

_VALUE_TYPE_BASES = frozenset(
    {
        "StrEnum",
        "Enum",
        "IntEnum",
        "Flag",
        "IntFlag",
        "TypedDict",
        "NamedTuple",
        "BaseModel",
        "Protocol",
    }
)
_EXCLUDED_BASES = frozenset({"StatesGroup", "CallbackData"})
_EXCLUDED_METHOD_DECORATORS = frozenset({"field_validator", "model_validator"})


class SymbolKind(StrEnum):
    """Index-scope kind of a collected symbol."""

    FUNC = "func"
    METHOD = "method"
    VALUE_TYPE = "value_type"
    ERROR = "error"
    SERVICE_CLASS = "service_class"
    CONST = "const"


@dataclass(frozen=True, slots=True)
class Symbol:
    """One in-scope public symbol, as one generated-index row.

    ``value`` is populated ONLY for ``kind == CONST``; ``signature``'s shape
    varies by kind — see the ``_collect_*`` construction sites below.
    """

    package: str
    module: str
    qualname: str
    kind: SymbolKind
    file: str
    line: int
    signature: str
    docstring_first_line: str | None
    value: str | None


def symbol_id(symbol: Symbol) -> str:
    """Stable identity — a file move reds the symbol as new (intended)."""
    return f"{symbol.file}::{symbol.qualname}"


def _package_of(file: str) -> str:
    if file.startswith("libs/"):
        return "libs"
    return file.split("/")[1]


def has_scan_roots(repo_root: Path) -> bool:
    """True when at least one symbol scan root exists under repo_root."""
    return any((repo_root / top).is_dir() for top in _SCAN_ROOTS)


def _base_tails(cls: griffe.Class) -> frozenset[str]:
    return frozenset(str(base).split(".")[-1] for base in cls.bases)


def _decorator_tails(fn: griffe.Function) -> frozenset[str]:
    """Final dotted segment of each decorator's callable path (alias-proof).

    `@field_validator("x")`, `@pydantic.field_validator("x")` and an aliased
    import all end in the same segment; when griffe cannot resolve the path
    (exotic alias), fall back to the raw expression's tail — never raise.
    """
    tails: set[str] = set()
    for dec in fn.decorators:
        try:
            path = dec.callable_path
        except griffe.NameResolutionError:
            path = str(dec.value).split("(")[0]
        tails.add(path.split(".")[-1])
    return frozenset(tails)


def _first_doc_line(member: griffe.Object) -> str | None:
    if member.docstring is None or not member.docstring.value.strip():
        return None
    return member.docstring.value.strip().splitlines()[0].strip()


def _signature(fn: griffe.Function) -> str:
    params = ", ".join(p.name for p in fn.parameters if p.name not in ("self", "cls"))
    returns = str(fn.returns) if fn.returns is not None else "None"
    return f"{fn.name}({params}) -> {returns}"


def _class_kind(cls: griffe.Class) -> SymbolKind | None:
    """Classify a class; None = excluded entirely (FSM/callback noise)."""
    if cls.name.endswith(("Error", "Exception")):
        return SymbolKind.ERROR
    tails = _base_tails(cls)
    if tails & _EXCLUDED_BASES:
        return None
    if tails & _VALUE_TYPE_BASES or "dataclass" in cls.labels:
        return SymbolKind.VALUE_TYPE
    return SymbolKind.SERVICE_CLASS


def _module_in_scope(mod: griffe.Module) -> bool:
    # mod.filepath, NEVER mod.relative_filepath — the latter resolves against the
    # process CWD and raises on a tree outside it (same trap as in
    # _repo_relative_file below; a namespace-package dir crashed the whole scan).
    filepath = mod.filepath
    if isinstance(filepath, list):  # namespace package — a dir, not a module file
        return False
    name = filepath.name
    return name != "__init__.py" and not name.startswith("_")


def _repo_relative_file(mod: griffe.Module, repo_root: Path) -> str:
    # relative_filepath is CWD-relative (absolute when the tree is elsewhere,
    # e.g. a pytest tmp_path) — anchor on repo_root explicitly instead.
    filepath = mod.filepath
    if isinstance(filepath, list):  # namespace package — no single file
        filepath = filepath[0]
    return filepath.resolve().relative_to(repo_root.resolve()).as_posix()


def _collect_class(cls: griffe.Class, file: str, out: list[Symbol]) -> None:
    kind = _class_kind(cls)
    if kind is None:
        return
    out.append(
        Symbol(
            package=_package_of(file),
            module=cls.module.path,
            qualname=cls.name,
            kind=kind,
            file=file,
            line=cls.lineno or 0,
            signature=cls.name,
            docstring_first_line=_first_doc_line(cls),
            value=None,
        )
    )
    for member in cls.members.values():
        if isinstance(member, griffe.Alias) or member.name.startswith("_"):
            continue
        if isinstance(member, griffe.Function):
            if _decorator_tails(member) & _EXCLUDED_METHOD_DECORATORS:
                continue
            out.append(
                Symbol(
                    package=_package_of(file),
                    module=cls.module.path,
                    qualname=f"{cls.name}.{member.name}",
                    kind=SymbolKind.METHOD,
                    file=file,
                    line=member.lineno or 0,
                    signature=_signature(member),
                    docstring_first_line=_first_doc_line(member),
                    value=None,
                )
            )


def _collect_member(member: griffe.Object, file: str, out: list[Symbol]) -> None:
    if isinstance(member, griffe.Class):
        _collect_class(member, file, out)
        return
    if isinstance(member, griffe.Function):
        if "/handlers/" in file:
            return
        out.append(
            Symbol(
                package=_package_of(file),
                module=member.module.path,
                qualname=member.name,
                kind=SymbolKind.FUNC,
                file=file,
                line=member.lineno or 0,
                signature=_signature(member),
                docstring_first_line=_first_doc_line(member),
                value=None,
            )
        )
        return
    if isinstance(member, griffe.Attribute) and member.name.isupper():
        value = str(member.value) if member.value is not None else None
        signature = (
            f"{member.name} = {member.value}" if value is not None else member.name
        )
        out.append(
            Symbol(
                package=_package_of(file),
                module=member.module.path,
                qualname=member.name,
                kind=SymbolKind.CONST,
                file=file,
                line=member.lineno or 0,
                signature=signature,
                docstring_first_line=_first_doc_line(member),
                value=value,
            )
        )


def _walk_module(mod: griffe.Module, repo_root: Path, out: list[Symbol]) -> None:
    in_scope = _module_in_scope(mod)
    file = _repo_relative_file(mod, repo_root)
    for member in mod.members.values():
        if isinstance(member, griffe.Alias):  # FIRST — predicates raise on aliases
            continue
        if isinstance(member, griffe.Module):
            _walk_module(member, repo_root, out)
            continue
        if not in_scope or "/providers/" in file or member.name.startswith("_"):
            continue
        _collect_member(member, file, out)


def collect_symbols(repo_root: Path) -> tuple[Symbol, ...]:
    """All in-scope public symbols under apps/ + libs/, sorted by ``symbol_id``."""
    if not has_scan_roots(repo_root):
        # A root with NEITHER scan dir is a broken walk (renamed roots, wrong
        # --root), never "an empty repo" — a [] here once let --shrink heal the
        # whole W4 baseline in one green run.
        raise RuntimeError(
            f"no symbol scan root ({'/'.join(_SCAN_ROOTS)}) under {repo_root}"
        )
    out: list[Symbol] = []
    for top in _SCAN_ROOTS:
        if not (repo_root / top).is_dir():
            continue
        # try_relative_path=False: the default resolves "apps" against the process
        # CWD before search_paths — a fixture-tree walk would load the real repo.
        loaded = griffe.load(top, search_paths=[repo_root], try_relative_path=False)
        if isinstance(loaded, griffe.Module):
            _walk_module(loaded, repo_root, out)
    return tuple(sorted(out, key=symbol_id))
