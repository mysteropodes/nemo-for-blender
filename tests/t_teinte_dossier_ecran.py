"""Dans la vraie timeline : la pastille d'un dossier ouvre les couleurs ; Cmd+clic sur son triangle montre « Géométrie »"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import folders, menus, precomp, tl_places

vus = []
dessine = menus.AK_MT_label.draw


def espion(self, context):
    vus.append(context.object.name if context.object else None)
    dessine(self, context)


def prep():
    for n in "ABC":
        with vue():
            bpy.ops.nemo_kit.add_layer(kind="RECT")
        bpy.context.object.name = n
    with vue():
        folders.new(bpy.context, [O("B")], "Lot")
        T.pick(bpy.context, [O("A")])
    menus.AK_MT_label.draw = espion


def lot():
    return bpy.data.collections["Lot 1"]


def lignes():
    r = G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=r):
        return T.rows(bpy.context, r)[1]


def dossier(place, **m):
    def f():
        r = G("DOPESHEET_EDITOR", "CHANNELS")
        q = next(s for s in lignes() if s[0] == lot() and s[1] == T.ROW_FOLDER)
        clic(r.x + T.px(place), r.y + (q[2] + q[3]) / 2, **m)
    return f


geo = lambda: any(s[1] == skin.TR_ROW for s in lignes())
deroule([esc, prep, rien, rien, rien, lambda: ok("un dossier ouvert ne montre que ses calques", lot().ak_ouvert and not geo(), [s[1] for s in lignes()]), shot("sans"),
         dossier(tl_places.LABEL), rien, rien, rien, lambda: ok("la pastille ouvre les couleurs, sur ce dossier", vus and vus[-1] == precomp.ctl(lot()).name, vus), shot("couleurs"), esc, rien, rien,
         dossier(tl_places.TWIRL, oskey=True), rien, rien, lambda: ok("Cmd+triangle : sa géométrie", geo() and lot().ak_ouvert, [s[1] for s in lignes()]), shot("avec"),
         dossier(tl_places.TWIRL, oskey=True), rien, rien, lambda: ok("et la même encore la cache", not geo() and lot().ak_ouvert),
         dossier(tl_places.TWIRL), rien, rien, lambda: ok("le triangle seul replie le dossier", not lot().ak_ouvert), lambda: ok("dessin sans erreur", not skin._error, skin._error)])
