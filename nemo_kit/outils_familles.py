"""Les familles d'outils, comme dans After : quels outils, quelle touche, et le dernier pris"""
import bpy

SHAPES, SOLIDS, CAMERA, PAINT = ("RECT", "ROUND", "ELLIPSE", "POLYGON", "STAR"), ("CUBE", "SPHERE", "CYLINDER", "CONE"), ("ORBIT", "PAN", "DOLLY"), ("BRUSH", "STAMP", "ERASER")
VIEWS = ("HAND", "TURN") if "view_camera_roll" in bpy.types.RegionView3D.bl_rna.properties else ("HAND",)
DRAWN = ("G_LINE", "G_BOX", "G_CIRCLE")


#          titre, outils, touche
FAMILY = {"VIEW": ("Vue", VIEWS, "H"), "CAMERA": ("Caméra", CAMERA, "C"), "SHAPE": ("Formes", SHAPES, "Q"), "SOLID": ("Objets 3D", SOLIDS, ""), "PEN": ("Plume", ("PEN", "POINTS", "FEATHER"), "G"),
          "PAINT": ("Peinture", (*PAINT, "ROTO"), "B"), "PUPPET": ("Marionnette", ("PUPPET", "SHAPPER"), "P"),
          "LINES": ("Traits dessinés", ("STROKES", "LASSO", "POINTS"), ""), "DRAWN": ("Formes dessinées", DRAWN, "Q")}
_last = {}                                              # famille : le dernier outil pris


def last(k):
    return _last.get(k, FAMILY[k][1][0])


def took(tool):
    """L'outil pris devient celui de ses familles"""
    for k, (_t, L, _c) in FAMILY.items():
        if tool in L:
            _last[k] = tool
