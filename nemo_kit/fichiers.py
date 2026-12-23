"""Les petits fichiers de réglages du kit : lire, et garder"""
import json
import os
import bpy
from . import tl_reprise


def store(name, default):
    p = os.path.join(bpy.utils.extension_path_user(__package__, create=True), name)
    try:
        with open(p, encoding="utf-8") as f:
            return p, json.loads(tl_reprise.words(f.read()))      # un bouton d'avant la 0.7 cite d'anciennes commandes
    except (OSError, ValueError):
        return p, default


def keep(name, data):
    p, _d = store(name, None)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
