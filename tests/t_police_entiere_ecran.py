"""Dans le volet Texte : le bouton « Réparer » se montre quand les lettres du texte choisi sont en morceaux, et les refait"""
import os, sys, tempfile; sys.path.insert(0, os.path.dirname(__file__)); from ecran import *
from bl_ext.user_default.nemo_kit import panes, police_entiere as E, police_entiere_ui as EU, police_variable as V, polices_google_ui as U, ui
B = open(os.path.join(os.path.dirname(__file__), "police_variable.ttf"), "rb").read(); brut = os.path.join(tempfile.mkdtemp(), "Ma police.ttf"); open(brut, "wb").write(V.Variable(B, []).police(None))
BOUTONS, ALERTE = [], EU.alerte
class Note:
    """Note ce que le volet pose, sans rien y changer"""
    def __init__(self, l): self.l = l
    def row(self, **k): return Note(self.l.row(**k))
    def label(self, **k): self.l.label(**k)
    def operator(self, n, **k): BOUTONS.append(n); return self.l.operator(n, **k)
    def __setattr__(self, k, v): object.__setattr__(self, k, v) if k == "l" else setattr(self.l, k, v)
ui.police_entiere_ui.alerte = lambda l, d: ALERTE(Note(l), d)
def monte():
    with vue():
        bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=2, color=(.05, .06, .08), mode="2D"); bpy.ops.nemo_kit.add_layer(kind="TEXT")
    o = bpy.context.object; o.name = "Titre"; o.data.body = "IT"; o.data.font = bpy.data.fonts.load(brut)
    with vue(): panes.show(bpy.context, "Propriétés", "R")
def repare():
    with bpy.context.temp_override(window=W()): bpy.ops.nemo_kit.font_whole(name=O("Titre").data.font.name)
    BOUTONS.clear(); [a.tag_redraw() for a in W().screen.areas]
def faux(): ok("les lettres se refont", U.unie(O("Titre").data.font)); ok("et le bouton s'en va", not BOUTONS, BOUTONS)
lance([monte, *[rien] * 3, quand(lambda: BOUTONS, 1, 60), lambda: ok("le volet propose de réparer", "nemo_kit.font_whole" in BOUTONS, BOUTONS), shot("volet"), repare, *[rien] * 8, faux], .2)
