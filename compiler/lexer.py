"""PLY-based lexical analyzer for DataScript."""

import ast
from dataclasses import dataclass
import re

import ply.lex as lex


KEYWORDS = {
    "START": "START",
    "END": "END",
    "LOAD": "LOAD",
    "SHOW": "SHOW",
    "FILTER": "FILTER",
    "SELECT": "SELECT",
    "SORT": "SORT",
    "ASC": "ASC",
    "DESC": "DESC",
    "AVERAGE": "AVERAGE",
    "SUM": "SUM",
    "MEDIAN": "MEDIAN",
    "COUNT": "COUNT",
    "MAX": "MAX",
    "MIN": "MIN",
    "BARGRAPH": "BARGRAPH",
    "LINEGRAPH": "LINEGRAPH",
    "PIECHART": "PIECHART",
    "SAVE": "SAVE",
}


@dataclass(frozen=True)
class TokenInfo:
    """A stable, user-facing representation of a PLY token."""

    kind: str
    lexeme: str
    line: int
    column: int


class LexicalError(Exception):
    """Raised when source text contains an unsupported character or string."""

    def __init__(self, message: str, line: int, column: int) -> None:
        self.message = message
        self.line = line
        self.column = column
        super().__init__(message)


class Lexer:
    """Recognize DataScript keywords, names, literals, comments, and operators."""

    tokens = (
        "IDENTIFIER",
        "NUMBER",
        "STRING",
        "COMMENT",
        "NEWLINE",
        "COMMA",
        "GT",
        "LT",
        "GE",
        "LE",
        "EQ",
        "NE",
        "ASSIGN",
    ) + tuple(KEYWORDS.values())

    t_GE = r">="
    t_LE = r"<="
    t_EQ = r"=="
    t_NE = r"!="
    t_GT = r">"
    t_LT = r"<"
    t_ASSIGN = r"="
    t_COMMA = r","
    t_ignore = " \t\r"

    def __init__(self) -> None:
        self.source = ""
        self.last_tokens: list[TokenInfo] = []
        self.lexer = lex.lex(module=self)

    def t_COMMENT(self, token):
        r"\#.*|//[^\n]*"
        return token

    def t_STRING(self, token):
        r'"(?:\\.|[^"\\])*"'
        try:
            token.value = ast.literal_eval(token.value)
        except (SyntaxError, ValueError) as error:
            raise LexicalError(
                "invalid string literal",
                token.lineno,
                self.column_for_position(token.lexpos),
            ) from error
        return token

    def t_NUMBER(self, token):
        r"\d+(?:\.\d+)?"
        return token

    def t_IDENTIFIER(self, token):
        r"[A-Za-z_][A-Za-z0-9_]*"
        token.type = KEYWORDS.get(token.value.upper(), "IDENTIFIER")
        return token

    def t_NEWLINE(self, token):
        r"\n+"
        token.lexer.lineno += len(token.value)
        return token

    def t_error(self, token):
        """Report an unrecognized character with its source location."""
        line = token.lineno
        column = self.column_for_position(token.lexpos)
        character = token.value[0]
        if character == '"':
            message = "unterminated string literal"
        else:
            message = f"unexpected character {character!r}"
        raise LexicalError(message, line, column)

    def column_for_position(self, lex_position: int) -> int:
        """Return the one-based column at a PLY source offset."""
        line_start = self.source.rfind("\n", 0, lex_position) + 1
        return lex_position - line_start + 1

    def tokenize(self, source: str) -> list[TokenInfo]:
        """Scan source and retain token details for the GUI and CLI."""
        self.source = source
        self.lexer.lineno = 1
        self.lexer.input(source)
        result = []

        while token := self.lexer.token():
            lexeme = source[token.lexpos : token.lexpos + self._lexeme_length(token)]
            result.append(
                TokenInfo(
                    kind=token.type,
                    lexeme=lexeme,
                    line=token.lineno,
                    column=self.column_for_position(token.lexpos),
                )
            )

        self.last_tokens = result
        return result

    def _lexeme_length(self, token) -> int:
        """Recover source spelling after PLY converts string-literal values."""
        if token.type == "STRING":
            match = re.match(r'"(?:\\.|[^"\\])*"', self.source[token.lexpos :])
            return len(match.group()) if match else len(token.value) + 2
        return len(token.value)
