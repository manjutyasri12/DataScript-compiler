"""Semantic checks for DataScript programs and CSV-backed symbols."""

import csv
from pathlib import Path

from compiler.parser import Command, Program
from compiler.symbol_table import SymbolTable
from compiler.utils import Diagnostic, SemanticError, resolve_input_path


NUMERIC_OPERATIONS = {"AVERAGE", "SUM", "MEDIAN", "MAX", "MIN", "LINEGRAPH"}


class SemanticAnalyzer:
    """Validate command order, CSV metadata, columns, operators, and data types."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root.resolve()
        self.symbol_table = SymbolTable()
        self.columns: dict[str, str] = {}
        self.resolved_load_path: Path | None = None

    def analyze(self, program: Program) -> SymbolTable:
        """Validate the AST and return its populated symbol table."""
        commands = list(program.commands)
        diagnostics: list[Diagnostic] = []
        loads = [command for command in commands if command.name == "LOAD"]

        if len(loads) != 1:
            diagnostics.append(
                Diagnostic("semantic", "A program must contain exactly one LOAD command.")
            )
        elif not commands or commands[0] is not loads[0]:
            diagnostics.append(
                Diagnostic(
                    "semantic",
                    "LOAD must be the first command.",
                    loads[0].line,
                    loads[0].column,
                )
            )
        else:
            self._load_csv(loads[0], diagnostics)

        if not self.symbol_table.define("$dataframe", "variable", "DataFrame", "program"):
            diagnostics.append(
                Diagnostic("semantic", "Duplicate variable '$dataframe'.")
            )

        loaded = self.resolved_load_path is not None
        active_columns = set(self.columns)
        for command in commands:
            if command.name == "LOAD":
                continue
            if not loaded:
                diagnostics.append(
                    Diagnostic(
                        "semantic",
                        f"{command.name} requires a valid LOAD command first.",
                        command.line,
                        command.column,
                    )
                )
                continue
            self._check_command(command, diagnostics, active_columns)
            if command.name == "SELECT":
                selected_columns = set(command.arguments[0])
                if selected_columns.issubset(active_columns):
                    active_columns = selected_columns

        if diagnostics:
            raise SemanticError(diagnostics)
        return self.symbol_table

    def _load_csv(self, command: Command, diagnostics: list[Diagnostic]) -> None:
        """Read a CSV header and infer each column's simple data type."""
        filename = command.arguments[0]
        path = resolve_input_path(self.project_root, filename)
        if not path.is_file():
            diagnostics.append(
                Diagnostic(
                    "semantic",
                    f"CSV file not found: {filename!r}.",
                    command.line,
                    command.column,
                )
            )
            return

        try:
            with path.open("r", encoding="utf-8-sig", newline="") as stream:
                reader = csv.reader(stream)
                header = next(reader, None)
                if not header:
                    diagnostics.append(
                        Diagnostic(
                            "semantic",
                            "CSV file is empty or has no header.",
                            command.line,
                            command.column,
                        )
                    )
                    return
                duplicates = sorted({name for name in header if header.count(name) > 1})
                for name in duplicates:
                    diagnostics.append(
                        Diagnostic(
                            "semantic",
                            f"Duplicate variable/column name {name!r} in CSV header.",
                            command.line,
                            command.column,
                        )
                    )
                if any(not name.strip() for name in header):
                    diagnostics.append(
                        Diagnostic(
                            "semantic",
                            "CSV headers cannot be empty.",
                            command.line,
                            command.column,
                        )
                    )
                    return
                rows = list(reader)
        except (OSError, UnicodeError, csv.Error) as error:
            diagnostics.append(
                Diagnostic(
                    "semantic",
                    f"Could not read CSV file: {error}.",
                    command.line,
                    command.column,
                )
            )
            return

        self.resolved_load_path = path
        for index, name in enumerate(header):
            values = [row[index] for row in rows if len(row) > index and row[index].strip()]
            data_type = self._infer_type(values)
            self.columns[name] = data_type
            self.symbol_table.define(name, "column", data_type, "dataframe")
        self.symbol_table.define(filename, "dataset", "CSV", "program", str(path))

    @staticmethod
    def _infer_type(values: list[str]) -> str:
        """Infer numeric columns from CSV values; empty and mixed columns are text."""
        if not values:
            return "string"
        try:
            for value in values:
                float(value)
            return "number"
        except ValueError:
            return "string"

    def _check_command(
        self,
        command: Command,
        diagnostics: list[Diagnostic],
        active_columns: set[str],
    ) -> None:
        """Check command-specific column references and value compatibility."""
        if command.name in {"SHOW", "COUNT", "SAVE"}:
            return

        names = command.arguments[0] if command.name == "SELECT" else (command.arguments[0],)
        for name in names:
            if name not in active_columns:
                diagnostics.append(
                    Diagnostic(
                        "semantic",
                        f"Column {name!r} is not available in the current data. "
                        "Check the CSV header and any preceding SELECT command.",
                        command.line,
                        command.column,
                    )
                )

        if command.name == "SELECT" and len(set(names)) != len(names):
            diagnostics.append(
                Diagnostic(
                    "semantic",
                    "SELECT contains a duplicate column name.",
                    command.line,
                    command.column,
                )
            )

        for name in names:
            if (
                name in self.columns
                and command.name in NUMERIC_OPERATIONS
                and self.columns[name] != "number"
            ):
                diagnostics.append(
                    Diagnostic(
                        "semantic",
                        f"{command.name} requires a numeric column; {name!r} is "
                        f"{self.columns[name]}.",
                        command.line,
                        command.column,
                    )
                )

        if command.name == "FILTER" and command.arguments[0] in self.columns:
            self._check_filter(command, diagnostics)

    def _check_filter(
        self,
        command: Command,
        diagnostics: list[Diagnostic],
    ) -> None:
        """Ensure a filter operator and literal match the column's inferred type."""
        column, operator, value = command.arguments
        data_type = self.columns[column]
        if operator == "=":
            diagnostics.append(
                Diagnostic(
                    "semantic",
                    "Use == for equality comparisons; = is not a filter operator.",
                    command.line,
                    command.column,
                    "Use == for equality comparisons.",
                )
            )
        elif data_type == "number" and not isinstance(value, (int, float)):
            diagnostics.append(
                Diagnostic(
                    "semantic",
                    f"Numeric column {column!r} must be compared with a number.",
                    command.line,
                    command.column,
                )
            )
        elif data_type == "string" and (
            not isinstance(value, str) or operator not in {"==", "!="}
        ):
            diagnostics.append(
                Diagnostic(
                    "semantic",
                    f"Text column {column!r} supports only == or != with a quoted string.",
                    command.line,
                    command.column,
                )
            )
