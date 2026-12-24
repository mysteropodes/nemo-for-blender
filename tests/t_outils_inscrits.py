"""Chaque touche d'un outil garde ses réglages : une commande inscrite après l'outil la laisserait partir à vide"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import outils_inscrits
def touches():
    kc, n = bpy.context.window_manager.keyconfigs.addon, 0
    for t in outils_inscrits.tous():
        voulu, vide = list(t.bl_keymap), []
        km = kc.keymaps.get(t._bl_tool.keymap[0]); L = list(km.keymap_items) if km else []
        for op, e, p in voulu:
            i = next((i for i in L if i.idname == op and i.type == e["type"] and i.value == e["value"] and all(getattr(i, k) in (v, bool(v)) for k, v in e.items() if k not in ("type", "value", "any"))), None)
            faux = [(k, v) for k, v in (p or {}).get("properties", ()) if i is None or i.properties is None or getattr(i.properties, k, None) != v and abs(getattr(i.properties, k, 9e9) - v if isinstance(v, float) else 1) > 1e-4]
            n += 1
            if i is None or faux: vide.append((op, e["type"], faux))
        ok("les touches de " + t.bl_label, not vide, vide)
    ok("il y en a", n > 40, n)
lance([rien, rien, touches])
