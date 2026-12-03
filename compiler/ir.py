"""Intermediate representation for the DataScript compiler."""

from dataclasses import dataclass

from compiler.parser import Command, Program


@dataclass(frozen=True)
class IRInstruction:
    """An operation independent of both source syntax and Python syntax."""

    opcode: str
    operands: tuple[object, ...]
    line: int

    def render(self) -> str:
        """Format the instruction for display in a report or the GUI."""
        if self.opcode == "LOAD_FILE":
            return f"LOAD_FILE {self.operands[0]}"
        if self.opcode == "FILTER_COLUMN":
            column, operator, value = self.operands
            return f"FILTER_COLUMN {column} {operator} {value!r}"
        if self.opcode == "SELECT_COLUMNS":
            return f"SELECT_COLUMNS {', '.join(self.operands[0])}"
        if self.opcode == "SORT_COLUMN":
            return f"SORT_COLUMN {self.operands[0]} {self.operands[1]}"
        if self.opcode in {
            "AVG_COLUMN",
            "SUM_COLUMN",
            "MEDIAN_COLUMN",
            "MAX_COLUMN",
            "MIN_COLUMN",
        }:
            return f"{self.opcode} {self.operands[0]}"
        if self.opcode == "COUNT_ROWS":
            return "COUNT_ROWS"
        if self.opcode == "SHOW_DATA":
            return "SHOW_DATA"
        if self.opcode.startswith("CHART_"):
            return f"{self.opcode} {self.operands[0]}"
        if self.opcode == "SAVE_FILE":
            return f"SAVE_FILE {self.operands[0]}"
        return f"{self.opcode} {' '.join(map(str, self.operands))}".rstrip()


COMMAND_TO_OPCODE = {
    "AVERAGE": "AVG_COLUMN",
    "SUM": "SUM_COLUMN",
    "MEDIAN": "MEDIAN_COLUMN",
    "MAX": "MAX_COLUMN",
    "MIN": "MIN_COLUMN",
    "BARGRAPH": "CHART_BAR",
    "LINEGRAPH": "CHART_LINE",
    "PIECHART": "CHART_PIE",
}


def lower_to_ir(program: Program) -> list[IRInstruction]:
    """Translate AST commands into an ordered list of compiler instructions."""
    instructions = []
    for command in program.commands:
        instruction = _lower_command(command)
        if instruction is not None:
            instructions.append(instruction)
    return instructions


def _lower_command(command: Command) -> IRInstruction | None:
    """Translate one source statement into its IR equivalent."""
    name = command.name
    if name == "LOAD":
        opcode, operands = "LOAD_FILE", command.arguments
    elif name == "SHOW":
        opcode, operands = "SHOW_DATA", ()
    elif name == "COUNT":
        opcode, operands = "COUNT_ROWS", ()
    elif name == "FILTER":
        opcode, operands = "FILTER_COLUMN", command.arguments
    elif name == "SELECT":
        opcode, operands = "SELECT_COLUMNS", command.arguments
    elif name == "SORT":
        opcode, operands = "SORT_COLUMN", command.arguments
    elif name == "SAVE":
        opcode, operands = "SAVE_FILE", command.arguments
    else:
        opcode = COMMAND_TO_OPCODE[name]
        operands = command.arguments
    return IRInstruction(opcode, tuple(operands), command.line)


def format_ir(instructions: list[IRInstruction]) -> str:
    """Render a complete, numbered IR listing."""
    return "\n".join(
        f"{index:02d}: {instruction.render()}"
        for index, instruction in enumerate(instructions, start=1)
    )
