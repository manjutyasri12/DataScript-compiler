"""Streamlit interface for compiling and running DataScript programs."""

import streamlit as st

from main import CompilationResult, PROJECT_ROOT, compile_source, run_source


SAMPLE_FILE = PROJECT_ROOT / "input" / "sample.ds"


def _sample_source() -> str:
    """Load the starter program used by a fresh GUI session."""
    return SAMPLE_FILE.read_text(encoding="utf-8")


def _show_compilation(result: CompilationResult) -> None:
    """Display token, parser, semantic, symbol, IR, and codegen results."""
    st.subheader("Compilation status")
    if result.succeeded:
        st.success("Compilation completed successfully.")
    else:
        st.error("Compilation failed.")

    if result.diagnostics:
        with st.expander("Error panel", expanded=True):
            for diagnostic in result.diagnostics:
                st.error(str(diagnostic))

    with st.expander("Token table", expanded=True):
        if result.tokens:
            st.dataframe(
                [
                    {
                        "Kind": token.kind,
                        "Lexeme": token.lexeme,
                        "Line": token.line,
                        "Column": token.column,
                    }
                    for token in result.tokens
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No tokens were produced.")

    left, right = st.columns(2)
    with left:
        st.markdown("**Parse result**")
        st.info(result.parse_result)
    with right:
        st.markdown("**Semantic result**")
        st.info(result.semantic_result)

    with st.expander("Symbol table"):
        if result.symbol_table:
            st.dataframe(result.symbol_table, use_container_width=True, hide_index=True)
        else:
            st.info("The symbol table is empty.")

    with st.expander("Intermediate representation"):
        st.code(result.ir_text or "No IR generated.", language="text")

    with st.expander("Generated Python"):
        if result.generated_code:
            st.code(result.generated_code, language="python")
        else:
            st.info("Python code is generated after successful semantic analysis.")


def main() -> None:
    """Render the DataScript compiler workbench."""
    st.set_page_config(page_title="DataScript Compiler", page_icon="📊", layout="wide")
    st.title("DataScript Compiler")
    st.caption("A mini compiler for data analysis — from source language to Python.")

    if "source_code" not in st.session_state:
        st.session_state.source_code = _sample_source()
    if "compilation" not in st.session_state:
        st.session_state.compilation = None
    if "execution" not in st.session_state:
        st.session_state.execution = None

    st.markdown("### Source code editor")
    st.text_area(
        "Write DataScript",
        key="source_code",
        height=330,
        label_visibility="collapsed",
        help="Commands are case-insensitive. Use # or // to write comments.",
    )
    compile_button, run_button, clear_button = st.columns([1, 1, 1])

    if compile_button.button("Compile", type="primary", use_container_width=True):
        st.session_state.compilation = compile_source(
            st.session_state.source_code,
            PROJECT_ROOT,
        )
        st.session_state.execution = None

    if run_button.button("Run", use_container_width=True):
        compilation, execution = run_source(
            st.session_state.source_code,
            PROJECT_ROOT,
        )
        st.session_state.compilation = compilation
        st.session_state.execution = execution

    if clear_button.button("Clear", use_container_width=True):
        st.session_state.source_code = ""
        st.session_state.compilation = None
        st.session_state.execution = None

    result = st.session_state.compilation
    if result is not None:
        _show_compilation(result)

    execution = st.session_state.execution
    if execution is not None:
        st.subheader("Output console")
        if execution.stdout:
            st.code(execution.stdout, language="text")
        if execution.stderr:
            st.error(execution.stderr)
        if execution.return_code:
            st.error(f"Generated program exited with status {execution.return_code}.")
        chart_files = sorted((PROJECT_ROOT / "output").glob("chart_*.png"))
        if chart_files:
            st.subheader("Charts")
            for chart in chart_files:
                st.image(str(chart), caption=chart.name, use_container_width=True)


if __name__ == "__main__":
    main()
