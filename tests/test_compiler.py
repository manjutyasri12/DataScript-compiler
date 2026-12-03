"""Focused tests for the DataScript compiler pipeline."""

import csv
from pathlib import Path
import tempfile
import unittest

from main import compile_source, run_source


VALID_PROGRAM = """\
START
LOAD "students.csv"
SHOW
FILTER Marks >= 60
SELECT Name, Marks
SORT Marks DESC
AVERAGE Marks
SUM Marks
MEDIAN Marks
COUNT
MAX Marks
MIN Marks
BARGRAPH Marks
LINEGRAPH Marks
PIECHART Name
SAVE "result.csv"
END
"""


class CompilerPipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.project_root = Path(self.temporary_directory.name)
        input_directory = self.project_root / "input"
        input_directory.mkdir()
        with (input_directory / "students.csv").open(
            "w",
            encoding="utf-8",
            newline="",
        ) as stream:
            writer = csv.writer(stream)
            writer.writerow(("Name", "Marks", "Department"))
            writer.writerows(
                (
                    ("Asha", 82, "Computer Science"),
                    ("Ravi", 56, "Electronics"),
                    ("Meera", 91, "Computer Science"),
                    ("Kiran", 67, "Information Technology"),
                )
            )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_supported_commands_compile_and_execute(self) -> None:
        compilation, execution = run_source(VALID_PROGRAM, self.project_root)

        self.assertTrue(compilation.succeeded, compilation.diagnostics)
        self.assertIsNotNone(execution)
        self.assertEqual(execution.return_code, 0)
        self.assertIn("AVERAGE of Marks: 80.0", execution.stdout)
        self.assertIn("SUM of Marks: 240", execution.stdout)
        self.assertIn("MEDIAN of Marks: 82.0", execution.stdout)
        self.assertIn("Row count: 3", execution.stdout)
        self.assertIn("MAX of Marks: 91", execution.stdout)
        self.assertIn("MIN of Marks: 67", execution.stdout)
        self.assertIn("MEDIAN_COLUMN Marks", compilation.ir_text)
        self.assertEqual(
            {path.name for path in (self.project_root / "output").glob("chart_*.png")},
            {
                "chart_bar_marks.png",
                "chart_line_marks.png",
                "chart_pie_name.png",
            },
        )
        with (self.project_root / "output" / "result.csv").open(
            "r",
            encoding="utf-8",
            newline="",
        ) as stream:
            saved_rows = list(csv.DictReader(stream))
        self.assertEqual([row["Name"] for row in saved_rows], ["Meera", "Asha", "Kiran"])
        compile(compilation.generated_code, "<generated>", "exec")

    def test_symbol_table_contains_requested_fields_and_dataset_value(self) -> None:
        compilation = compile_source(
            'START\nLOAD "students.csv"\nCOUNT\nEND\n',
            self.project_root,
        )

        self.assertTrue(compilation.succeeded, compilation.diagnostics)
        self.assertEqual(
            set(compilation.symbol_table[0]),
            {"identifier", "category", "data_type", "scope", "value"},
        )
        dataset = next(
            symbol for symbol in compilation.symbol_table
            if symbol["category"] == "dataset"
        )
        self.assertEqual(dataset["value"], str(self.project_root / "input" / "students.csv"))

    def test_unknown_command_has_location_and_correction(self) -> None:
        compilation = compile_source(
            'START\nLOAD "students.csv"\n  AVERAGEE Marks\nEND\n',
            self.project_root,
        )

        diagnostic = compilation.diagnostics[0]
        self.assertEqual(diagnostic.stage, "syntax")
        self.assertEqual((diagnostic.line, diagnostic.column), (3, 3))
        self.assertEqual(diagnostic.suggestion, "Did you mean 'AVERAGE'?")

    def test_semantic_errors_report_command_location(self) -> None:
        compilation = compile_source(
            'START\nLOAD "students.csv"\nAVERAGE Name\nEND\n',
            self.project_root,
        )

        diagnostic = compilation.diagnostics[0]
        self.assertEqual(diagnostic.stage, "semantic")
        self.assertEqual((diagnostic.line, diagnostic.column), (3, 1))
        self.assertIn("requires a numeric column", diagnostic.message)

    def test_missing_csv_is_a_semantic_error(self) -> None:
        compilation = compile_source(
            'START\nLOAD "missing.csv"\nCOUNT\nEND\n',
            self.project_root,
        )

        self.assertFalse(compilation.succeeded)
        self.assertIn("CSV file not found", compilation.diagnostics[0].message)

    def test_lexical_error_reports_line_and_column(self) -> None:
        compilation = compile_source('START\n  LOAD "students.csv"\n@\nEND\n', self.project_root)

        diagnostic = compilation.diagnostics[0]
        self.assertEqual(diagnostic.stage, "lexical")
        self.assertEqual((diagnostic.line, diagnostic.column), (3, 1))
        self.assertIn("unexpected character '@'", diagnostic.message)

    def test_duplicate_csv_headers_are_rejected(self) -> None:
        with (self.project_root / "input" / "duplicate.csv").open(
            "w",
            encoding="utf-8",
            newline="",
        ) as stream:
            csv.writer(stream).writerow(("Marks", "Marks"))

        compilation = compile_source(
            'START\nLOAD "duplicate.csv"\nCOUNT\nEND\n',
            self.project_root,
        )

        self.assertFalse(compilation.succeeded)
        self.assertIn(
            "Duplicate variable/column name",
            compilation.diagnostics[0].message,
        )

    def test_missing_column_is_rejected(self) -> None:
        compilation = compile_source(
            'START\nLOAD "students.csv"\nAVERAGE MissingColumn\nEND\n',
            self.project_root,
        )

        self.assertFalse(compilation.succeeded)
        self.assertIn("not available in the current data", compilation.diagnostics[0].message)


if __name__ == "__main__":
    unittest.main()
