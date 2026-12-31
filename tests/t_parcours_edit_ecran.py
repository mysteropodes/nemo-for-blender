"""Une leçon lancée depuis le mode Edit : elle retrouve la timeline, et rend Edit à la fin ; le plan de la personne n'a pas bougé"""
import os, sys
sys.path.insert(0, os.environ["AK_TESTS"])
from parcours_aide import *
from bl_ext.user_default.nemo_kit import edit_mode as M, edit_range as er
V = {}


def edit(): bpy.ops.nemo_kit.edit(); bpy.ops.ed.undo_push(message="Edit")
def garde(): V["plan"] = repr(er.lis()); V["groupe"] = er.groupe() is not None; ok("Edit est ouvert, avec son plan", M.on() and M.zone() and V["groupe"], V)
def dedans(): ok(N + " : la timeline est revenue", not M.on() and any(a.type == "DOPESHEET_EDITOR" for a in W().screen.areas)); ok(N + " : l'élément est encadré", r() and r().rects and not r().away, r() and r().away)
def quitte(): b = r().buttons["QUIT"]; clic((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
def rendu(): ok("la leçon finie, Edit revient", r() is None and M.on() and M.zone() is not None); ok("le plan n'a pas bougé", repr(er.lis()) == V["plan"], (V["plan"], er.lis()))


deroule([travail, rien, rien, edit, rien, rien, rien, garde, ouvre, pret(0), *montre(0), dedans, shot("edit_lecon"), quitte, quand(lambda: r() is None, 1, 60), rien, rien, rien, rendu, shot("edit_revenu")])
