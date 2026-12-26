"""Importer un SVG comme on le fait à la main : Cmd+I et le dépôt, dans l'onglet Motion puis dans Animation 2D pinceau en main ; les libellés ; le dépôt dans la timeline et le panneau Projet."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ecran import *
from bl_ext.user_default.nemo_kit import comp, footage, paint, svg2d
C = bpy.context; F = OUT + "/dessin.svg"; GARDE = "Mur"      # un nom écrit dans le SVG
open(F, "w").write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><rect id="Ciel" width="1280" height="720" fill="#bfe3ff"/><g id="Maison"><rect id="Mur" x="400" y="300" width="400" height="300" fill="#e0a040"/><path id="Toit" d="M360 300L600 120L840 300z" fill="#b03020" stroke="#401010" stroke-width="10" stroke-linejoin="round"/><circle cx="600" cy="230" r="30" fill="white" stroke="#401010" stroke-width="6"/></g><text id="Titre" x="60" y="100" font-family="Arial" font-size="60" fill="#103060">Bonjour</text></svg>')
comp.setup(S(), 1280, 720, 25, 4, (1, 1, 1), "2D")
nav = lambda: next((w for w in C.window_manager.windows if any(a.type == "FILE_BROWSER" for a in w.screen.areas)), None)
def ferme():
    w = nav()
    if w:
        with C.temp_override(window=w, area=next(a for a in w.screen.areas if a.type == "FILE_BROWSER")): bpy.ops.file.cancel()
def cmd_i(): touche("I", oskey=True)
def ouvert(n): return lambda: ok(n, nav() is not None)
def depose(ou):
    def f():
        a = A(ou)
        with C.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW")): bpy.ops.nemo_kit.import_footage("INVOKE_DEFAULT", directory=OUT, files=[{"name": "dessin.svg"}])
    return f
def accueil():
    for ou in ("VIEW_3D", "DOPESHEET_EDITOR", "NLA_EDITOR"):
        a = next((a for a in W().screen.areas if a.type == ou), None)
        if a is None: print("ABSENT", ou); continue
        with C.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW")):
            L = [(k.bl_idname, k.bl_label) for k in bpy.types.FileHandler.__subclasses__() if ".svg" in getattr(k, "bl_file_extensions", "") and k.poll_drop(C)]; print("ACCUEIL", ou, L); ok(f"déposer un SVG sur {ou}", any("footage" in q[0] for q in L), L)
def retour(): simule(W(), type="RET", value="PRESS", x=W().width // 2, y=W().height // 2); simule(W(), type="RET", value="RELEASE", x=W().width // 2, y=W().height // 2)
def motion(): ok("Motion : le SVG arrive en calques", bpy.data.collections.get("dessin") is not None and any(o.name.startswith("Mur") for o in S().objects), [o.name for o in S().objects])
def en2d():
    with vue(): bpy.ops.object.select_all(action="DESELECT"); bpy.ops.nemo_kit.mode2d(on=True); bpy.ops.nemo_kit.frames(do="LAYER"); bpy.ops.ed.undo_push(message="essai")
def deux_d(): o = C.object or W().view_layer.objects.active; R["o"] = o; ok("Animation 2D : pinceau en main", o.mode == "PAINT_GREASE_PENCIL", o.mode)
def traits(): o = R["o"]; n = len(o.data.layers[0].frames[0].drawing.strokes); ok("Animation 2D : le SVG devient des traits du calque choisi", n >= 8, n); ok("pinceau toujours en main", o.mode == "PAINT_GREASE_PENCIL", o.mode)
def recommence():
    with vue(): bpy.ops.ed.undo()
def rendu_annule(): o = W().view_layer.objects.active; n = len(o.data.layers[0].frames[0].drawing.strokes); ok("annuler enlève les traits", n == 0, n)
def menu(n):
    def f():
        with vue(): bpy.ops.wm.call_menu(name=n)
    return f
lance([lambda: ev(900, 600), accueil, cmd_i, rien, rien, ouvert("Motion : Cmd+I ouvre le choix du fichier"), ferme, rien, shot("motion_vide"), menu("AK_MT_file"), rien, shot("menu_fichier"), esc, depose("VIEW_3D"), rien, shot("motion_question"), retour, rien, rien, motion, shot("motion"),
       en2d, rien, rien, deux_d, cmd_i, rien, rien, ouvert("Animation 2D : Cmd+I ouvre le choix du fichier"), ferme, rien, accueil, depose("VIEW_3D"), rien, shot("2d_question"), retour, rien, rien, traits, lambda: ok("les aplats n'ont pas de filet noir autour", all(s.hide_stroke for s in R["o"].data.layers[0].frames[0].drawing.strokes if s.fill_id)), shot("2d"), recommence, rien, rendu_annule, rien], .6)
