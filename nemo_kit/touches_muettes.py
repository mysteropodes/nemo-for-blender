"""Les touches de Blender qui n'ont pas de sens dans une compo : une frappe au hasard fusionnait des calques, remettait une position à zéro ou perdait la vue.
Inscrites en premier, donc les dernières servies : toute touche du kit passe devant. Hors d'une compo, Blender les garde"""
import bpy
from . import touches_base
from .machine import CMD
from .units import comp_view, in_timeline

S, A, C = "shift", "alt", "ctrl"                        # C vaut aussi pour Cmd
DIGITS = "ONE", "TWO", "THREE", "FOUR", "FIVE"
CALQUES = [("D", S), ("D", A), ("G", A), ("R", A), ("S", A), ("P", A), ("X", S), ("H", S), ("H", A), ("H", C), ("L", S), ("L", C), ("M",), ("M", S), ("M", C), ("J", C), ("A", C), ("P", C), ("K", S), ("PERIOD", C),
           ("ZERO", C), *((d, C) for d in DIGITS)]
VUE = [("NUMPAD_SLASH",), ("NUMPAD_SLASH", A), ("NUMPAD_PERIOD",), ("NUMPAD_PERIOD", C), ("NUMPAD_0", C), ("NUMPAD_0", C, A), ("C", S), ("B", A), ("B", C), ("Z", S), ("Z", A), ("Z", S, A), ("TAB", S), ("TAB", C, S), ("SPACE", S),
       ("EQUAL", C, S), ("MINUS", C, S), ("ACCENT_GRAVE", S), ("ACCENT_GRAVE", C), ("Q", C, A), *((f"NUMPAD_{n}", *m) for n in (1, 3, 7) for m in ((C,), (S,), (C, S))), *((f"NUMPAD_{n}", C) for n in (2, 4, 6, 8)),
       ("NUMPAD_4", S), ("NUMPAD_6", S)]
MODE = [("Q", A), ("TAB", C)]
TEMPS = [("D", S), ("E", S), ("E", C), ("K", S), ("K", A), ("K", C), ("M", C), ("TAB", S), ("TAB", C), ("O", A, S), ("V", C, S), ("P", C, A), ("B", A)]
PLAGE = [("P", A), ("END", C), ("HOME", C)]
AIRES = [(f"F{n}", S) for n in (1, 2, 4, 7, 8, 10, 11, 12)]      # changeaient l'éditeur sous la souris


class AK_OT_hush(bpy.types.Operator):
    "Touche sans effet dans une compo"
    bl_idname, bl_label = "nemo_kit.hush", "Touche sans effet"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        return {"FINISHED"} if comp_view(context) or in_timeline(context) else {"PASS_THROUGH"}


def put(kc, items):
    for name, space, L in (("Object Mode", "EMPTY", CALQUES), ("3D View", "VIEW_3D", VUE + AIRES), ("Object Non-modal", "EMPTY", MODE), ("Dopesheet", "DOPESHEET_EDITOR", TEMPS + AIRES), ("Animation", "EMPTY", PLAGE)):
        km = kc.keymaps.new(name=name, space_type=space)
        for key, *mods in L:
            for c in {C, CMD} if C in mods else (C,):
                touches_base.add(items, km, "nemo_kit.hush", key, [c if m == C else m for m in mods])
    touches_base.add(items, kc.keymaps.new(name="3D View", space_type="VIEW_3D"), "nemo_kit.hush", "MOUSESMARTZOOM", value="ANY")      # deux doigts tapés deux fois : la vue s'isolait


def register():
    bpy.utils.register_class(AK_OT_hush)


def unregister():
    bpy.utils.unregister_class(AK_OT_hush)
