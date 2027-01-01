"""Une vue figée ne calcule plus rien : Blender y dessine en fil de fer, sous l'image figée (vue_figee.py). Son vrai réglage se note sur l'écran : il revient même si Blender s'est fermé entre-temps"""
import bpy

CLE = "ak_vue_figee"
VIVES = {"MATERIAL", "RENDERED"}


def _rang(a):
    return next((str(i) for i, q in enumerate(a.id_data.areas) if q == a), "")


def figee(a):
    return CLE in a.id_data and _rang(a) in a.id_data[CLE]


def genre(a):
    """Le réglage d'affichage choisi pour cette vue, figée ou non"""
    return a.id_data[CLE][_rang(a)] if figee(a) else a.spaces.active.shading.type


def regle(a, v):
    """Change le réglage d'affichage. Une vue figée le prend en se réveillant"""
    if figee(a):
        a.id_data[CLE][_rang(a)] = v
    elif a.spaces.active.shading.type != v:
        a.spaces.active.shading.type = v


def fige(a):
    scr, sh = a.id_data, a.spaces.active.shading
    if sh.type in VIVES:
        if CLE not in scr:
            scr[CLE] = {}
        scr[CLE][_rang(a)] = sh.type
        sh.type = "WIREFRAME"


def rend(a):
    if figee(a):
        v, d = genre(a), a.id_data[CLE]
        del d[_rang(a)]
        if not len(d):
            del a.id_data[CLE]
        a.spaces.active.shading.type = v


def rend_tout():
    """Toutes les vues, même celles des espaces de travail qu'on ne voit pas"""
    for scr in bpy.data.screens:
        if CLE in scr:
            for a in scr.areas:
                if a.type == "VIEW_3D":
                    rend(a)
            scr.pop(CLE, None)                          # une zone a pu changer d'éditeur
