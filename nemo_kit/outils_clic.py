"""Reconnaître le double-clic sur un bouton d'outil : Blender n'envoie à un bouton que des clics simples. Ce qu'il fait est dans outils_double"""
import time
import bpy
from .outils_familles import SHAPES

TWICE = ("HAND", "ZOOM", *SHAPES)                       # leurs boutons répondent au double-clic
_click = ["", 0.0]


def twice(tool, event):
    """Le même bouton vient d'être cliqué deux fois ? Une touche tapée deux fois ne compte pas"""
    if event.type != "LEFTMOUSE" or tool not in TWICE:
        _click[0] = ""
        return False
    now, wait = time.monotonic(), bpy.context.preferences.inputs.mouse_double_click_time / 1000
    yes = _click[0] == tool and now - _click[1] < wait
    _click[:] = "" if yes else tool, now
    return yes
