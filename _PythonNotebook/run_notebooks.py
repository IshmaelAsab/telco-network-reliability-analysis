"""Convert notebooks_src/*.py (jupytext percent format) to .ipynb and execute them in order.

Usage (from the project root):
    .venv/Scripts/python _PythonNotebook/run_notebooks.py            # all notebooks
    .venv/Scripts/python _PythonNotebook/run_notebooks.py 03 05      # selected notebooks
"""
import sys
import time
from pathlib import Path

import jupytext
import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent
KERNEL = "telco-reliability"

selected = sys.argv[1:]
sources = sorted((HERE / "notebooks_src").glob("[0-9][0-9]_*.py"))
if selected:
    sources = [s for s in sources if s.name[:2] in selected]

for src in sources:
    nb = jupytext.read(src)
    nb.metadata["kernelspec"] = {"name": KERNEL, "display_name": "Python (telco-reliability)", "language": "python"}
    out = HERE / (src.stem + ".ipynb")
    t = time.time()
    client = NotebookClient(nb, timeout=3600, kernel_name=KERNEL, resources={"metadata": {"path": str(HERE)}})
    try:
        client.execute()
        status = "ok"
    except Exception as exc:  # keep the partially executed notebook for diagnosis
        status = f"FAILED: {type(exc).__name__}: {str(exc).splitlines()[-1] if str(exc) else ''}"
    nbformat.write(nb, out)
    print(f"{src.stem:<40} {status} ({time.time() - t:,.0f}s)")
    if status != "ok":
        sys.exit(1)
