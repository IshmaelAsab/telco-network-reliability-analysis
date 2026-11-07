"""Print the text outputs of executed notebooks (for review). Usage: python show_outputs.py 03 04"""
import sys
from pathlib import Path

import nbformat

HERE = Path(__file__).resolve().parent
for nb_id in sys.argv[1:]:
    path = next(HERE.glob(f"{nb_id}_*.ipynb"))
    print(f"\n######## {path.name}")
    for cell in nbformat.read(path, 4).cells:
        if cell.cell_type != "code":
            continue
        for out in cell.get("outputs", []):
            if out.get("output_type") == "stream":
                print(out["text"].rstrip())
            elif out.get("output_type") == "execute_result" and "text/plain" in out.get("data", {}):
                text = out["data"]["text/plain"]
                print(text if len(text) < 2500 else text[:2500] + "\n...")
            elif out.get("output_type") == "error":
                print("ERROR:", out["ename"], out["evalue"])
