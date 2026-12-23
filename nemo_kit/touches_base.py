"""Inscrire et retirer des touches : ce que partagent les fichiers qui posent des raccourcis. Chacun garde sa liste d'inscriptions."""
import json


def add(items, km, op, key, mods=(), props=None, value="PRESS", **k):
    i = km.keymap_items.new(op, key, value, **{m: True for m in mods}, **k)
    for n, v in (props or {}).items():
        setattr(i.properties, n, v)
    items.append((km, i))


def via(items, km, op, key, mods=(), props=None, tl=False, value="PRESS"):
    """La touche passe par nemo_kit.key, qui ne répond que dans une compo ; tl : la commande s'exécute dans la timeline"""
    add(items, km, "nemo_kit.key", key, mods, {"op": op, "args": json.dumps(props or {}), "tl": tl}, value)


def clear(items):
    for km, i in items:
        try:
            km.keymap_items.remove(i)
        except (ReferenceError, RuntimeError):
            pass
    items.clear()
