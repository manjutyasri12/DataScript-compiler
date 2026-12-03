"""PLY yacc parser and abstract syntax tree definitions for DataScript."""

from dataclasses import dataclass
from difflib import get_close_matches
from typing import Any

import ply.yacc as yacc

from compiler.lexer import Lexer


COMMAND_NAMES = (
    "LOAD",
    "SHOW",
    "FILTER",
    "SELECT",
    "SORT",
    "AVERAGE",
    "SUM",
    "MEDIAN",
    "COUNT",
    "MAX",
    "MIN",
    "BARGRAPH",
    "LINEGRAPH",
    "PIECHART",
    "SAVE",
)


@dataclass(frozen=True)
class Command:
    """A single parsed DataScript statement."""

    name: str
    arguments: tuple[Any, ...]
    line: int
    column: int = 1


@dataclass(frozen=True)
class Program:
    """The complete DataScript program between START and END."""

    commands: tuple[Command, ...]


class ParseError(Exception):
    """Raised when the token stream does not match the DataScript grammar."""

    def __init__(
        self,
        message: str,
        line: int,
        column: int,
        suggestion: str | None = None,
    ) -> None:
        self.message = message
        self.line = line
        self.column = column
        self.suggestion = suggestion
        super().__init__(message)


class Parser:
    """Parse DataScript source into a compact, typed abstract syntax tree."""

    tokens = Lexer.tokens
    start = "program"

    def __init__(self) -> None:
        self.data_lexer = Lexer()
        self.parser = yacc.yacc(
            module=self,
            start=self.start,
            debug=False,
            write_tables=False,
        )

    def parse(self, source: str) -> Program:
        """Parse source, raising a line-aware error on the first invalid token."""
        self.data_lexer.source = source
        self.data_lexer.lexer.lineno = 1
        result = self.parser.parse(
            source,
            lexer=self.data_lexer.lexer,
            tracking=True,
        )
        if result is None:
            raise ParseError("the source did not contain a program", 1, 1)
        return result

    def p_program(self, production):
        "program : START NEWLINE command_lines END optional_newline"
        production[0] = Program(tuple(production[3]))

    def p_optional_newline(self, production):
        """optional_newline : NEWLINE
                            | empty"""

    def p_command_lines(self, production):
        """command_lines : command_lines command_line
                         | command_line"""
        if len(production) == 2:
            production[0] = production[1]
        else:
            production[0] = production[1] + production[2]

    def p_command_line(self, production):
        """command_line : command optional_comment NEWLINE
                        | COMMENT NEWLINE
                        | NEWLINE"""
        if len(production) == 4:
            production[0] = [production[1]]
        elif len(production) == 3:
            production[0] = []
        else:
            production[0] = []

    def p_optional_comment(self, production):
        """optional_comment : COMMENT
                            | empty"""

    def p_command_load(self, production):
        "command : LOAD STRING"
        production[0] = Command(
            "LOAD",
            (production[2],),
            production.lineno(1),
            self.data_lexer.column_for_position(production.lexpos(1)),
        )

    def p_command_no_arguments(self, production):
        """command : SHOW
                   | COUNT"""
        production[0] = Command(
            production[1],
            (),
            production.lineno(1),
            self.data_lexer.column_for_position(production.lexpos(1)),
        )

    def p_command_column(self, production):
        """command : AVERAGE IDENTIFIER
                   | SUM IDENTIFIER
                   | MEDIAN IDENTIFIER
                   | MAX IDENTIFIER
                   | MIN IDENTIFIER
                   | BARGRAPH IDENTIFIER
                   | LINEGRAPH IDENTIFIER
                   | PIECHART IDENTIFIER"""
        production[0] = Command(
            production.slice[1].type,
            (production[2],),
            production.lineno(1),
            self.data_lexer.column_for_position(production.lexpos(1)),
        )

    def p_command_filter(self, production):
        """command : FILTER IDENTIFIER comparison filter_value"""
        production[0] = Command(
            "FILTER",
            (production[2], production[3], production[4]),
            production.lineno(1),
            self.data_lexer.column_for_position(production.lexpos(1)),
        )

    def p_command_select(self, production):
        "command : SELECT identifier_list"
        production[0] = Command(
            "SELECT",
            (tuple(production[2]),),
            production.lineno(1),
            self.data_lexer.column_for_position(production.lexpos(1)),
        )

    def p_command_sort(self, production):
        "command : SORT IDENTIFIER optional_direction"
        production[0] = Command(
            "SORT",
            (production[2], production[3]),
            production.lineno(1),
            self.data_lexer.column_for_position(production.lexpos(1)),
        )

    def p_command_save(self, production):
        "command : SAVE STRING"
        production[0] = Command(
            "SAVE",
            (production[2],),
            production.lineno(1),
            self.data_lexer.column_for_position(production.lexpos(1)),
        )

    def p_identifier_list(self, production):
        """identifier_list : IDENTIFIER
                           | identifier_list COMMA IDENTIFIER"""
        if len(production) == 2:
            production[0] = [production[1]]
        else:
            production[0] = production[1] + [production[3]]

    def p_optional_direction(self, production):
        """optional_direction : ASC
                              | DESC
                              | empty"""
        production[0] = production[1] if len(production) == 2 else "ASC"

    def p_comparison(self, production):
        """comparison : GT
                      | LT
                      | GE
                      | LE
                      | EQ
                      | NE
                      | ASSIGN"""
        production[0] = {
            "GT": ">",
            "LT": "<",
            "GE": ">=",
            "LE": "<=",
            "EQ": "==",
            "NE": "!=",
            "ASSIGN": "=",
        }[production.slice[1].type]

    def p_filter_value(self, production):
        """filter_value : NUMBER
                        | STRING"""
        value = production[1]
        if production.slice[1].type == "NUMBER":
            value = float(value) if "." in value else int(value)
        production[0] = value

    def p_empty(self, production):
        "empty :"
        production[0] = None

    def p_error(self, token):
        """Convert PLY's parser callback into a readable diagnostic."""
        if token is None:
            source = self.data_lexer.source
            line = source.count("\n") + 1
            column = self.data_lexer.column_for_position(len(source))
            raise ParseError("unexpected end of file; expected END", line, column)
        value = token.value
        suggestion = None
        match = (
            get_close_matches(value.upper(), COMMAND_NAMES, n=1, cutoff=0.65)
            if token.type == "IDENTIFIER"
            else []
        )
        if token.type == "IDENTIFIER" and (value.upper() == value or match):
            message = f"unknown command or keyword {value!r}"
            if match:
                suggestion = f"Did you mean {match[0]!r}?"
        else:
            message = f"unexpected token {value!r}"
        raise ParseError(
            message,
            token.lineno,
            self.data_lexer.column_for_position(token.lexpos),
            suggestion,
        )
