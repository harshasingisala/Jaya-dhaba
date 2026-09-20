import json

from generate_portions_code import PROMPT_DATA

def update_js():
    js_path = r"c:\Users\Rakesh\Jaya-dhaba\frontend\src\data\paperMenuPortions.js"
    lines = ["export const PAPER_MENU_PORTIONS = {"]
    for k in sorted(PROMPT_DATA.keys()):
        val = PROMPT_DATA[k]
        val_str = ", ".join(f"{vk}: {vv}" for vk, vv in val.items())
        lines.append(f'  "{k}": {{ {val_str} }},')
    lines.append("};\n")
    lines.append('export function normalizePaperMenuName(name) {')
    lines.append('  return String(name || "").trim().toLowerCase().replace(/\\s+/g, " ");')
    lines.append('}\n')
    
    with open(js_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Updated {js_path}")

def update_py():
    py_path = r"c:\Users\Rakesh\Jaya-dhaba\backend\services\portion_pricing.py"
    with open(py_path, "r", encoding="utf-8") as f:
        content = f.read()
        
    # Get functions after PAPER_MENU_PORTIONS
    marker = "def normalize_name"
    idx = content.find(marker)
    if idx == -1:
        raise Exception("Marker not found in portion_pricing.py")
    rest = content[idx:]
    
    lines = [
        "from __future__ import annotations",
        "",
        "import re",
        "",
        "",
        "PAPER_MENU_PORTIONS: dict[str, dict[str, int]] = {"
    ]
    for k in sorted(PROMPT_DATA.keys()):
        val = PROMPT_DATA[k]
        val_str = ", ".join(f'"{vk}": {vv}' for vk, vv in val.items())
        lines.append(f'    "{k}": {{{val_str}}},')
    lines.append("}")
    lines.append("")
    lines.append("")
    
    new_content = "\n".join(lines) + rest
    with open(py_path, "w", encoding="utf-8") as f:
        f.write(new_content)
    print(f"Updated {py_path}")

if __name__ == "__main__":
    update_js()
    update_py()
