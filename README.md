# DataScript: A Mini Compiler for Data Analysis

DataScript is a small, modular compiler-design project. It translates a
line-oriented data-analysis language into executable Python using PLY, pandas,
and matplotlib. It is intended for learning and demonstration, not as a
production data-processing service.

## Architecture

```text
DataScript source
      |
      v
Lexical analysis -----------------> Token stream
      |
      v
Syntax analysis ------------------> Abstract syntax tree
      |
      v
Semantic analysis ----------------> Diagnostics
      |
      v
Symbol table generation ----------> Identifier/type/scope/value records
      |
      v
Intermediate representation (IR)
      |
      v
Optional IR optimization (not currently enabled)
      |
      v
Python code generation -----------> output/generated.py
      |
      v
Execution ------------------------> Console, result CSV, charts
```

### Compiler flowchart

```text
 [Read .ds source]
         |
         v
 [Lexical analysis] --error--> [Report line/column]
         |
         v
 [Syntax analysis] ---error--> [Report line/column + suggestion]
         |
         v
 [Semantic checks + symbol table] --error--> [Report semantic diagnostic]
         |
         v
 [Lower AST into IR]
         |
         v
 [Generate output/generated.py]
         |
         v
 [Execute generated Python]
         |
         +----> console / output CSV / chart images
```

## Project layout

```text
datascript compiler/
├── compiler/
│   ├── __init__.py
│   ├── lexer.py
│   ├── parser.py
│   ├── semantic.py
│   ├── symbol_table.py
│   ├── ir.py
│   ├── codegen.py
│   └── utils.py
├── input/
│   ├── sample.ds
│   ├── full_features.ds
│   ├── invalid_command.ds
│   └── students.csv
├── output/
│   ├── generated.py
│   └── (result CSV and chart images are created when the sample runs)
├── gui.py
├── main.py
├── tests/
│   └── test_compiler.py
├── requirements.txt
├── grammar.txt
└── README.md
```

## Language example

```text
START

LOAD "students.csv"
SHOW
FILTER Marks > 60
AVERAGE Marks
MAX Marks
COUNT
BARGRAPH Marks
SAVE "result.csv"

END
```

Commands and keywords are case-insensitive. Column names are case-sensitive;
file paths follow the host operating system's rules. Comments begin with `#` or
`//`. `SELECT` columns use commas, and `SORT` accepts optional `ASC` or `DESC`.
For example:

```text
SELECT Name, Marks
SORT Marks DESC
FILTER Department == "Computer Science"
```

`COUNT` reports rows remaining at its location in the program. `FILTER` also
filters the dataframe used by later commands. `SAVE` writes the current
dataframe under `output/` for relative paths.

## Supported commands

| Command | Syntax | Behavior |
|---|---|---|
| `LOAD` | `LOAD "students.csv"` | Load one CSV; it must be the first command. |
| `SHOW` | `SHOW` | Print the current dataframe. |
| `FILTER` | `FILTER Marks >= 60` | Keep rows matching a typed comparison. |
| `SELECT` | `SELECT Name, Marks` | Keep the listed columns. |
| `SORT` | `SORT Marks DESC` | Sort by a column (`ASC` is the default). |
| `AVERAGE`, `SUM`, `MEDIAN`, `MAX`, `MIN` | `MEDIAN Marks` | Print a numeric-column aggregate. |
| `COUNT` | `COUNT` | Print the current row count. |
| `BARGRAPH`, `LINEGRAPH`, `PIECHART` | `BARGRAPH Marks` | Save a chart image under `output/`. |
| `SAVE` | `SAVE "result.csv"` | Save the current dataframe under `output/`. |

Commands are case-insensitive. Column names and values are case-sensitive.
`FILTER` accepts numeric comparisons, or `==`/`!=` with quoted text; `=` is
recognized only to provide a targeted correction. A program must contain
exactly one `LOAD`, as its first command.

## Installation in Visual Studio Code

1. Open this project folder in VS Code.
2. Select a Python 3.10+ interpreter using **Python: Select Interpreter**.
3. Open **Terminal → New Terminal** in the project root.
4. Create and activate a virtual environment (PowerShell):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

5. Install the project dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

## Run the compiler

Compile the included sample and write Python code:

```powershell
python main.py compile
```

Compile a different source file:

```powershell
python main.py compile input\sample.ds
```

Compile and execute the generated Python:

```powershell
python main.py run
```

Launch the Streamlit workbench:

```powershell
python -m streamlit run gui.py
```

Run the focused automated tests:

```powershell
python -m unittest discover -s tests -v
```

The GUI editor provides **Compile**, **Run**, and **Clear** controls and shows
tokens, parse and semantic results, symbols, IR, generated code, console output,
and generated charts. `Run` recompiles the current editor contents before
execution.

## Sample result

With the included eight-row CSV, the sample filter `Marks > 60` keeps six rows.
The average of those marks is approximately `77.1667`; their maximum is `91`.
`COUNT` prints `6`, and `output/result.csv` contains the filtered rows.
`BARGRAPH Marks` creates `output/chart_bar_marks.png`.

The `input/full_features.ds` example demonstrates all commands. On the included
CSV, `FILTER Marks >= 60` keeps six rows; it selects `Name` and `Marks`, then
prints average `77.1667`, sum `463`, median `77.5`, count `6`, maximum `91`, and
minimum `62`. It also creates bar, line, and pie charts and saves
`output/all_results.csv`. `input/invalid_command.ds` demonstrates a misspelled
command and the parser's suggested correction.

The generated program uses pandas to read/filter/save tabular data and
matplotlib to save charts. Generated code runs as a child Python process with
the project root as its working directory.

## Screenshots (placeholders)

Add screenshots after running the interface:

1. **Compiler workbench** — source editor and action buttons.
2. **Compilation details** — tokens, parser result, symbols, and IR.
3. **Execution output** — console, saved CSV, and chart preview.

## Compiler design notes

- **Lexical analysis:** PLY recognizes keywords, identifiers, literals,
  operators, line breaks, and comments. Each displayed token includes a
  one-based source line and column.
- **Syntax analysis:** PLY yacc recognizes the grammar in `grammar.txt` and
  creates a small AST. Invalid syntax reports line and column, with a likely
  command correction when one is close.
- **Semantic analysis:** validates LOAD order and CSV existence, reads the CSV
  header, checks duplicate/missing columns, verifies numeric-only operations,
  and validates FILTER operand types and operators.
- **Symbol table:** shows identifier, category, data type, scope, and an
  optional value for the dataset, dataframe variable, and CSV columns. Since
  the language has no user-declared variables, duplicate-name checking applies
  to CSV headers and repeated SELECT columns.
- **Intermediate representation:** lowers commands into explicit instructions
  such as `LOAD_FILE`, `FILTER_COLUMN`, and `MEDIAN_COLUMN` before code
  generation. Optimization is an optional future stage and is not currently
  enabled.
- **Code generation:** emits a readable Python file. String and path values are
  Python-literal escaped rather than interpolated as executable source; emitted
  blocks include source-line comments.
- **Execution:** uses the selected Python interpreter in a child process and
  captures standard output and errors.
- **Testing:** `tests/test_compiler.py` checks successful compile/run, IR and
  generated Python, symbol-table shape, command typo diagnostics, and semantic
  failures for a missing CSV and invalid numeric operation.

## Project report summary

**Title:** DataScript: A Mini Compiler for Data Analysis  
**Objective:** Design a small domain-specific language and implement its
compiler pipeline through executable Python code generation.  
**Input:** A DataScript source file and a CSV dataset.  
**Output:** Generated Python, analysis output, an optional transformed CSV,
and graph images.  
**Tools:** Python, PLY, pandas, matplotlib, Streamlit, and Visual Studio Code.

### Viva questions and answers

1. **What is a compiler?** A program that translates a source language into a
   target language while checking its structure and meaning.
2. **What does the lexer produce?** A token stream with token kinds and source
   positions.
3. **What is the AST?** A tree-like structured representation of source
   constructs after syntax analysis.
4. **Why do semantic analysis after parsing?** A syntactically valid command
   can still refer to a missing column or use a text column in an average.
5. **What does the symbol table store here?** Dataset, dataframe, and column
   names with type and scope metadata.
6. **Why use an IR?** It separates the source syntax from target-language
   generation and makes later optimization or new backends possible.
7. **What is code generation?** Translating validated IR instructions into
   executable Python statements.
8. **How is a lexical error different from a syntax error?** A lexical error
   is an unrecognized character or malformed token; a syntax error is an
   invalid arrangement of recognized tokens.
9. **How does DataScript report a missing column?** Semantic analysis compares
   command references with columns read from the loaded CSV header.
10. **How could the compiler be extended?** Add expressions, aliases,
    conditional logic, optimizations, more data formats, and another target
    backend.

## Future enhancements

- Add a richer expression grammar, grouping, and aggregate aliases.
- Add static analysis for empty results and possible division-by-zero.
- Add optimization passes over the IR.
- Add an HTML or SQL backend and support additional input formats.
- Add automated unit tests and downloadable compilation reports in the GUI.
