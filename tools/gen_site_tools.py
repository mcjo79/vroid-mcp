"""Synchronise l'index des outils du site avec le registre MCP.

Les quatre pages (EN, FR, JA, ZH) affirment que leur index est « generated from
the live MCP registry », mais aucun script ne le produisait : l'index était resté
à 53 outils alors que le serveur en expose 59 depuis la 0.15.

Ce script comble les lignes manquantes dans le groupe existant (le groupe est
repéré par un outil ancre, pas par son libellé traduit), met à jour les compteurs
du groupe et les nombres d'outils de la page. Il est idempotent : relancé sans
nouvel outil, il ne modifie rien.

    python tools/gen_site_tools.py            # met à jour les quatre pages
    python tools/gen_site_tools.py --check    # ne modifie rien, code 1 si dérive

Les descriptions restent en anglais : c'est le choix du site (noms, arguments et
descriptions d'outils sont anglais pour tous les clients MCP).
"""
from __future__ import annotations

import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "mcp_server"))

import tool_i18n  # noqa: E402

PAGES = (
    "website/index.html",
    "website/fr/index.html",
    "website/ja/index.html",
    "website/zh/index.html",
)

# Outil ancre : le groupe qui contient cette ligne reçoit les nouveaux outils.
# (Les libellés de groupe sont traduits, l'ancre ne l'est pas.)
ANCHORS = {
    "vroid_status": (
        "vroid_probe",
    ),
    "vroid_camera": (
        "vroid_frame",
    ),
    "vroid_set_param": (
        "vroid_set_params",
    ),
    "vroid_remove_item": (
        "vroid_clear_slot",
    ),
    "vroid_list_hair_materials": (
        "vroid_get_hair_strand_points",
        "vroid_move_hair_strand_point",
        "vroid_duplicate_hair_strand",
        "vroid_set_hair_material",
        "vroid_list_hair_bones",
        "vroid_set_hair_bone",
    ),
}

BLOCK = re.compile(
    r'(<details class="tool-group"[^>]*>\s*<summary><span>[^<]*</span>'
    r'<span class="tool-badge">)(\d+)(</span></summary>)(.*?)(</details>)',
    re.S,
)

# Anciens nombres encore présents dans les métadonnées, la feuille de route ou
# les titres de section. Le remplacement n'a lieu qu'après l'ajout des outils.
COUNTS = (
    ("53 MCP tools", "59 MCP tools"),
    ("53 tools", "59 tools"),
    ("53 outils", "59 outils"),
    ("53 のツール", "59 のツール"),
    ("53 ツール", "59 ツール"),
    ("53 工具", "59 工具"),
    ("59 MCP tools", "61 MCP tools"),
    ("59 tools", "61 tools"),
    ("59 outils", "61 outils"),
    ("59 のツール", "61 のツール"),
    ("59 ツール", "61 ツール"),
    ("59 工具", "61 工具"),
    ("<dt>MCP tools</dt><dd>59</dd>", "<dt>MCP tools</dt><dd>61</dd>"),
    ("61 MCP tools", "63 MCP tools"),
    ("61 tools", "63 tools"),
    ("61 outils", "63 outils"),
    ("61 のツール", "63 のツール"),
    ("61 ツール", "63 ツール"),
    ("61 工具", "63 工具"),
    ("<dt>MCP tools</dt><dd>61</dd>", "<dt>MCP tools</dt><dd>63</dd>"),
)


def _cut(text: str, limit: int, ellipsis: bool) -> str:
    """Coupe au dernier espace avant ``limit`` (même style que les lignes existantes)."""
    if len(text) <= limit:
        return text
    head = text[:limit]
    if " " in head:
        head = head[: head.rfind(" ")]
    return head.rstrip(" ,;:") + ("…" if ellipsis else "")


def _row(name: str, description: str) -> str:
    # Les lignes existantes coupent l'attribut complet (nom + description) vers
    # 120 caractères, et la cellule vers 150 caractères avec une ellipsis.
    attr = html.escape(_cut(f"{name} {description}", 120, False), quote=True)
    cell = html.escape(_cut(description, 149, True), quote=True)
    return (
        f'          <tr data-tool="{attr}"><td><code>{name}</code></td>'
        f"<td>{cell}</td></tr>\n"
    )


def _sync_page(path: str, check: bool) -> tuple[bool, list[str]]:
    with open(path, encoding="utf-8") as fh:
        text = fh.read()

    blocks = list(BLOCK.finditer(text))
    if not blocks:
        raise SystemExit(f"{path}: aucun groupe d'outils trouvé")

    present = set(re.findall(r'<tr data-tool="(vroid_[a-z_]+)', text))
    missing = [n for n in tool_i18n.EN_TOOL_DESCRIPTIONS if n not in present]
    if not missing:
        return False, []

    # On écrit de la fin vers le début pour garder les offsets valides.
    patched = text
    for match in reversed(blocks):
        rows = set(re.findall(r'<tr data-tool="(vroid_[a-z_]+)', match.group(4)))
        extra = [n for n in missing if any(a in rows for a in ANCHORS if n in ANCHORS[a])]
        if not extra:
            continue
        body = match.group(4)
        insert_at = body.rfind("</tbody>")
        if insert_at < 0:
            raise SystemExit(f"{path}: groupe sans </tbody>")
        # Insérer au début de la ligne de </tbody> pour garder son indentation.
        line_start = body.rfind("\n", 0, insert_at) + 1
        new_rows = "".join(_row(n, tool_i18n.EN_TOOL_DESCRIPTIONS[n]) for n in extra)
        body = body[:line_start] + new_rows + body[line_start:]
        total = len(re.findall(r'<tr data-tool="', body))
        block = match.group(1) + str(total) + match.group(3) + body + match.group(5)
        patched = patched[: match.start()] + block + patched[match.end():]

    for old, new in COUNTS:
        patched = patched.replace(old, new)

    total_rows = len(re.findall(r'<tr data-tool="vroid_', patched))
    if total_rows != len(tool_i18n.EN_TOOL_DESCRIPTIONS):
        raise SystemExit(
            f"{path}: {total_rows} lignes après synchronisation, "
            f"{len(tool_i18n.EN_TOOL_DESCRIPTIONS)} attendues"
        )
    changed = patched != text
    if changed and not check:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(patched)
    return changed, missing


def main() -> int:
    check = "--check" in sys.argv
    drift = False
    for rel in PAGES:
        path = os.path.join(ROOT, rel)
        changed, missing = _sync_page(path, check)
        if changed:
            drift = True
            print(f"{rel}: {len(missing)} outil(s) ajouté(s) — {', '.join(missing)}")
        else:
            print(f"{rel}: à jour")
    if check and drift:
        print("Dérive détectée : relancer sans --check.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
