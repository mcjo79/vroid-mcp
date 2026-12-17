"""Confinement des chemins fichiers.

Inspiré de vroidstudio-mcp (MIT) : toutes les commandes qui lisent ou écrivent un fichier
(open, save-as, export VRM, calques PNG, custom items) n'acceptent que des chemins situés sous
une racine autorisée :

- par défaut : ~/Documents/VRoidMcp, <racine du projet>/out et <racine du projet>/work ;
- ou la variable d'environnement VROID_ALLOWED_ROOTS (chemins séparés par os.pathsep) ;
- ou le fichier config/allowed_roots.json : {"allowed_roots": ["D:/mes/modeles", ...]}.

Un chemin hors racine, relatif, un chemin réseau (\\\\serveur\\partage) ou contenant des
caractères de contrôle est refusé. Les liens symboliques sont résolus avant le test.
"""
import json
import os

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.environ.get("VROID_ALLOWED_ROOTS_CONFIG") or os.path.join(_ROOT, "config", "allowed_roots.json")


def _default_roots():
    return [
        os.path.join(os.path.expanduser("~"), "Documents", "VRoidMcp"),
        os.path.join(_ROOT, "out"),
        os.path.join(_ROOT, "work"),
    ]


def configured_roots():
    """Racines déclarées par l'utilisateur (env puis fichier), sans les défauts."""
    env = os.environ.get("VROID_ALLOWED_ROOTS")
    if env is not None:
        if env.strip() == "*":
            return ["*"]
        return [p for p in env.split(os.pathsep) if p.strip()]
    try:
        with open(CONFIG, encoding="utf-8") as fh:
            data = json.load(fh)
        raw = data.get("allowed_roots") or data.get("allowedRoots")
        if isinstance(raw, str):
            raw = [x for x in raw.split(os.pathsep) if x.strip()]
        if isinstance(raw, list) and raw:
            return [str(x) for x in raw if str(x).strip()]
    except (OSError, ValueError):
        pass
    return []


def allowed_roots():
    """Racines effectives (absolues, normalisées)."""
    raw = configured_roots()
    unrestricted = raw == ["*"]
    if unrestricted:
        return ["*"]
    candidates = raw or _default_roots()
    roots = []
    for r in candidates:
        r = os.path.expanduser(os.path.expandvars(str(r)))
        if not os.path.isabs(r):
            r = os.path.join(_ROOT, r)
        r = os.path.abspath(r)
        if r not in roots:
            roots.append(r)
    return roots


def _inside(full, root):
    try:
        common = os.path.commonpath([os.path.normcase(full), os.path.normcase(root)])
    except ValueError:  # lecteurs différents sous Windows
        return False
    return common == os.path.normcase(root)


def resolve(path, what="path"):
    """Valide un chemin de fichier et retourne sa forme absolue résolue.

    Lève ValueError avec un message actionnable si le chemin sort des dossiers autorisés.
    """
    if not isinstance(path, str) or not path.strip():
        raise ValueError(f"{what} is empty")
    p = path.strip()
    if any(ord(c) < 32 for c in p):
        raise ValueError(f"{what} contains control characters")
    if p.startswith("\\\\") or p.startswith("//"):
        raise ValueError("network and device paths are not allowed")
    if not os.path.isabs(p):
        raise ValueError(f"'{path}' must be an absolute path")
    if os.name == "nt" and ":" in p[2:]:
        raise ValueError("alternate data streams are not allowed")
    try:
        full = os.path.realpath(p)
    except (OSError, ValueError) as exc:
        raise ValueError(f"invalid path {path!r}: {exc}")
    roots = allowed_roots()
    if roots == ["*"]:
        return p
    for root in roots:
        if _inside(full, os.path.realpath(root)):
            return p
    raise ValueError(
        f"'{path}' is outside the allowed folders ({', '.join(roots)}); "
        "add the folder to config/allowed_roots.json (allowed_roots) or set VROID_ALLOWED_ROOTS")
