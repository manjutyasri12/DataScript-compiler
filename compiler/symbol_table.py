"""Symbol table for dataset, column, and compiler-variable metadata."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Symbol:
    """A named entity known to semantic analysis."""

    name: str
    kind: str
    data_type: str
    scope: str
    value: str | None = None


class SymbolTable:
    """Store symbols and detect duplicate names within the same namespace."""

    def __init__(self) -> None:
        self._symbols: list[Symbol] = []
        self._keys: set[tuple[str, str, str]] = set()

    def define(
        self,
        name: str,
        kind: str,
        data_type: str,
        scope: str,
        value: str | None = None,
    ) -> bool:
        """Add a symbol and return False when that scope already has the name."""
        key = (scope, kind, name)
        if key in self._keys:
            return False
        self._keys.add(key)
        self._symbols.append(Symbol(name, kind, data_type, scope, value))
        return True

    def lookup(self, name: str, kind: str | None = None) -> Symbol | None:
        """Find the most recently declared matching symbol."""
        for symbol in reversed(self._symbols):
            if symbol.name == name and (kind is None or symbol.kind == kind):
                return symbol
        return None

    def symbols(self) -> list[Symbol]:
        """Return a copy of the entries in declaration order."""
        return list(self._symbols)

    def as_records(self) -> list[dict[str, str | None]]:
        """Return symbol information in a UI-friendly table format."""
        return [
            {
                "identifier": symbol.name,
                "category": symbol.kind,
                "data_type": symbol.data_type,
                "scope": symbol.scope,
                "value": symbol.value,
            }
            for symbol in self._symbols
        ]
