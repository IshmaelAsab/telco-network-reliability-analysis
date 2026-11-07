"""Extract tables, columns, measures and relationships from the saved TMDL files.

The documentation is built from what is on disk, never from memory.
Usage: python extract_tmdl.py [definition_folder] [output_json]
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEF = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "Dashboard.SemanticModel" / "definition"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("model_catalog.json")


def unquote(name):
    name = name.strip()
    if name.startswith("'") and name.endswith("'"):
        name = name[1:-1].replace("''", "'")
    return name


def depth(line):
    return len(line) - len(line.lstrip("\t"))


def parse_table(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    table = {"name": None, "description": "", "columns": [], "measures": [], "isHidden": False,
             "partition": {"kind": "", "mode": "", "source": ""}}
    part = None
    src_lines = None
    pending_desc = []
    current = None
    expr_mode = False
    for raw in lines:
        if not raw.strip():
            continue
        d, s = depth(raw), raw.strip()
        if src_lines is not None:
            if d >= 3:
                src_lines.append(raw)
                continue
            # dedent the captured Power Query / DAX source
            ind = min(depth(x) for x in src_lines) if src_lines else 0
            part["source"] = "\n".join(x[ind:] for x in src_lines)
            src_lines = None
        if expr_mode and d >= 3 and current is not None:
            current["expression"] += ("\n" if current["expression"] else "") + raw[3:]
            continue
        expr_mode = False
        if s.startswith("///"):
            pending_desc.append(s[3:].strip())
            continue
        if d == 0 and s.startswith("table "):
            table["name"] = unquote(s[6:])
            table["description"] = " ".join(pending_desc)
            pending_desc = []
        elif d == 1 and s == "isHidden":
            table["isHidden"] = True
        elif d == 1 and (s.startswith("measure ") or s.startswith("column ")):
            kind = "measure" if s.startswith("measure ") else "column"
            body = s[len(kind) + 1:]
            m = re.match(r"('(?:[^']|'')+'|[^=]+?)\s*(=\s*(.*))?$", body)
            name, has_eq, expr = unquote(m.group(1)), m.group(2), (m.group(3) or "").strip()
            current = {"name": name, "description": " ".join(pending_desc)}
            pending_desc = []
            if kind == "measure":
                current.update({"expression": expr, "formatString": "", "displayFolder": "", "isHidden": False})
                table["measures"].append(current)
                expr_mode = bool(has_eq) and expr == ""
            else:
                current.update({"dataType": "", "isHidden": False, "sortByColumn": "", "formatString": "",
                                "calculated": bool(has_eq), "expression": expr})
                table["columns"].append(current)
                expr_mode = bool(has_eq) and expr == ""
        elif d == 1 and s.startswith("partition "):
            current, pending_desc = None, []
            part = table["partition"]
            part["kind"] = s.rsplit("=", 1)[1].strip() if "=" in s else ""
        elif d == 1:
            current, part = None, None  # hierarchy, annotation, etc.
            pending_desc = []
        elif d == 2 and part is not None and current is None:
            if s.startswith("mode:"):
                part["mode"] = s.split(":", 1)[1].strip()
            elif s.startswith("source"):
                rest = s.split("=", 1)[1].strip() if "=" in s else ""
                if rest:
                    part["source"] = rest
                else:
                    src_lines = []
        elif d == 2 and current is not None:
            if s == "isHidden":
                current["isHidden"] = True
            elif ":" in s:
                key, val = s.split(":", 1)
                if key in ("formatString", "displayFolder", "dataType", "sortByColumn", "dataCategory"):
                    current[key] = val.strip()
    if src_lines is not None and part is not None:
        ind = min(depth(x) for x in src_lines) if src_lines else 0
        part["source"] = "\n".join(x[ind:] for x in src_lines)
    return table


def parse_expressions(path):
    """Shared Power Query parameters (expressions.tmdl): name, value and description."""
    out, desc = [], []
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        s = raw.strip()
        if s.startswith("///"):
            desc.append(s[3:].strip())
        elif s.startswith("expression "):
            m = re.match(r"expression\s+('(?:[^']|'')+'|\S+)\s*=\s*(.*)$", s)
            out.append({"name": unquote(m.group(1)), "value": m.group(2).split(" meta ")[0].strip().strip('"'),
                        "description": " ".join(desc)})
            desc = []
        elif s and not raw.startswith("\t"):
            desc = []
    return out


def parse_relationships(path):
    rels, cur = [], None
    if not path.exists():
        return rels
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        s = raw.strip()
        if s.startswith("relationship "):
            cur = {"name": s[13:], "crossFilteringBehavior": "oneDirection", "isActive": True}
            rels.append(cur)
        elif cur and ":" in s:
            key, val = s.split(":", 1)
            cur[key.strip()] = val.strip()
    return rels


tables = [parse_table(p) for p in sorted((DEF / "tables").glob("*.tmdl"))]
catalog = {
    "source": str(DEF),
    "tables": [{"name": t["name"], "description": t["description"], "isHidden": t["isHidden"],
                "columnCount": len(t["columns"]), "measureCount": len(t["measures"]),
                "partitionKind": t["partition"]["kind"], "partitionMode": t["partition"]["mode"],
                "source": t["partition"]["source"]} for t in tables],
    "expressions": parse_expressions(DEF / "expressions.tmdl"),
    "columns": [dict(table=t["name"], **c) for t in tables for c in t["columns"]],
    "measures": [dict(table=t["name"], **m) for t in tables for m in t["measures"]],
    "relationships": parse_relationships(DEF / "relationships.tmdl"),
}
OUT.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
print(f"{len(catalog['tables'])} tables, {len(catalog['columns'])} columns, "
      f"{len(catalog['measures'])} measures, {len(catalog['relationships'])} relationships -> {OUT}")
