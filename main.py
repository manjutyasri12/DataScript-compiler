"""Command-line entry point and orchestration for the DataScript compiler."""

import argparse
from dataclasses import dataclass, field
from pathlib import Path
import sys

from compiler.codegen import CodeGenerator
from compiler.ir import IRInstruction, format_ir, lower_to_ir
from compiler.lexer import Lexer, LexicalError, TokenInfo
from compiler.parser import ParseError, Parser, Program
from compiler.semantic import SemanticAnalyzer
from compiler.utils import (
    Diagnostic,
    ExecutionResult,
    SemanticError,
    execute_generated,
)


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE = PROJECT_ROOT / "input" / "sample.ds"
GENERATED_FILE = PROJECT_ROOT / "output" / "generated.py"


@dataclass
class CompilationResult:
    """All useful outputs from a single compilation attempt."""

    tokens: list[TokenInfo] = field(default_factory=list)
    parse_result: str = "Not run"
    semantic_result: str = "Not run"
    symbol_table: list[dict[str, str | None]] = field(default_factory=list)
    instructions: list[IRInstruction] = field(default_factory=list)
    generated_code: str = ""
    diagnostics: list[Diagnostic] = field(default_factory=list)
    generated_path: Path | None = None
    program: Program | None = None

    @property
    def succeeded(self) -> bool:
        """Whether every compilation phase completed successfully."""
        return not self.diagnostics and bool(self.generated_code)

    @property
    def ir_text(self) -> str:
        """Return a human-readable representation of the current IR."""
        return format_ir(self.instructions)


def compile_source(source: str, project_root: Path = PROJECT_ROOT) -> CompilationResult:
    """Run lexical, syntax, semantic, IR, and code-generation phases."""
    result = CompilationResult()
    lexer = Lexer()
    try:
        result.tokens = lexer.tokenize(source)
    except LexicalError as error:
        result.diagnostics.append(
            Diagnostic(
                "lexical",
                error.message,
                error.line,
                error.column,
            )
        )
        return result

    try:
        result.program = Parser().parse(source)
        result.parse_result = (
            f"Syntax analysis successful: {len(result.program.commands)} commands."
        )
    except ParseError as error:
        result.parse_result = "Syntax analysis failed."
        result.diagnostics.append(
            Diagnostic(
                "syntax",
                error.message,
                error.line,
                error.column,
                error.suggestion,
            )
        )
        return result

    analyzer = SemanticAnalyzer(project_root)
    try:
        analyzer.analyze(result.program)
        result.semantic_result = "Semantic analysis successful."
    except SemanticError as error:
        result.semantic_result = "Semantic analysis failed."
        result.diagnostics.extend(error.diagnostics)
        result.symbol_table = analyzer.symbol_table.as_records()
        return result

    result.symbol_table = analyzer.symbol_table.as_records()
    result.instructions = lower_to_ir(result.program)
    result.generated_code = CodeGenerator(project_root).generate(result.instructions)
    result.generated_path = project_root / "output" / "generated.py"
    result.generated_path.parent.mkdir(parents=True, exist_ok=True)
    result.generated_path.write_text(result.generated_code, encoding="utf-8")
    return result


def run_source(source: str, project_root: Path = PROJECT_ROOT) -> tuple[
    CompilationResult, ExecutionResult | None
]:
    """Compile source and execute its generated Python only after success."""
    compilation = compile_source(source, project_root)
    if not compilation.succeeded or compilation.generated_path is None:
        return compilation, None
    execution = execute_generated(compilation.generated_path, project_root)
    return compilation, execution


def _read_source(path: Path) -> str:
    """Read a DataScript source file as UTF-8."""
    return path.read_text(encoding="utf-8")


def _print_compilation(result: CompilationResult) -> None:
    """Print compiler phase results in a terminal-friendly format."""
    print("=== Tokens ===")
    print(f"{'KIND':<14} {'LEXEME':<24} {'LINE':>4} {'COLUMN':>6}")
    for token in result.tokens:
        print(f"{token.kind:<14} {token.lexeme!r:<24} {token.line:>4} {token.column:>6}")

    print(f"\n=== Parse ===\n{result.parse_result}")
    print(f"\n=== Semantic Analysis ===\n{result.semantic_result}")
    if result.symbol_table:
        print("\n=== Symbol Table ===")
        for symbol in result.symbol_table:
            print(
                f"{symbol['category']:<10} {symbol['identifier']:<20} "
                f"{symbol['data_type']:<10} {symbol['scope']:<12} {symbol['value'] or ''}"
            )
    if result.instructions:
        print(f"\n=== Intermediate Representation ===\n{result.ir_text}")
    if result.generated_path:
        print(f"\nGenerated Python: {result.generated_path}")
    for diagnostic in result.diagnostics:
        print(f"\nERROR: {diagnostic}", file=sys.stderr)


def main() -> int:
    """Run the compile or compile-and-execute command."""
    argument_parser = argparse.ArgumentParser(
        description="Compile DataScript into executable Python."
    )
    argument_parser.add_argument(
        "action",
        nargs="?",
        choices=("compile", "run"),
        default="compile",
        help="compile to Python, or compile and execute (default: compile)",
    )
    argument_parser.add_argument(
        "source",
        nargs="?",
        type=Path,
        default=DEFAULT_SOURCE,
        help="DataScript source file (default: input/sample.ds)",
    )
    arguments = argument_parser.parse_args()

    try:
        source_text = _read_source(arguments.source)
    except OSError as error:
        print(f"Could not read {arguments.source}: {error}", file=sys.stderr)
        return 2

    if arguments.action == "run":
        compilation, execution = run_source(source_text)
    else:
        compilation = compile_source(source_text)
        execution = None

    _print_compilation(compilation)
    if not compilation.succeeded:
        return 1
    if execution is not None:
        print("\n=== Output Console ===")
        print(execution.stdout, end="")
        if execution.stderr:
            print(execution.stderr, file=sys.stderr, end="")
        return execution.return_code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
