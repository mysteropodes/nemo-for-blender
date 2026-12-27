"""Travailler à plusieurs : gestes des deux côtés, conflit, annuler, dossiers, compo posée, commentaires, calque effacé. Deux Blender"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from a_deux import *
import porte
from bl_ext.user_default.nemo_kit import folders, remarques as R, remarques_compo as RC
if HOTE:
    compo(1280, 720); s = bpy.context.scene
    for k in ("RECT", "ELLIPSE", "SOLID"): A.add_layer(kind=k)
    tourne(.1); ses = PS.partage("Ana", box=False); dit("code", ses.codes["modifier"]); lu("b_la"); ok("les deux sont là", len(ses.gens) == 2)
    bpy.ops.ed.undo_push(message="avant"); ob("Rectangle").location.x = 3; bpy.ops.ed.undo_push(message="bouge"); tourne(1.2); dit("a1"); lu("b1"); tourne(1)
    ok("le texte de l'invité arrive", any(o.type == "FONT" for o in s.objects)); ok("et sa position", abs(ob("Ellipse").location.y - 2) < 1e-4)
    # annuler ne défait que son propre geste
    bpy.ops.ed.undo(); tourne(2); s = bpy.context.scene
    ok("annuler défait mon geste", abs(ob("Rectangle").location.x) < 1e-4); ok("et garde le calque de l'autre", any(o.type == "FONT" for o in s.objects)); ok("et la position qu'il a donnée", abs(ob("Ellipse").location.y - 2) < 1e-4)
    dit("a2"); lu("b2")
    folders.new(bpy.context, [ob("Rectangle"), ob("Ellipse")], "Groupe"); bpy.ops.ed.undo_push(message="dossier"); tourne(1.5); dit("a3", repr(etat())); lu("b3"); dit("a4", repr(etat())); lu("b4")
    # un dossier devient une compo : ses calques changent de compo
    c = next(c for c in s.collection.children_recursive if c.name == "Groupe"); comp_layer.convert(bpy.context, c, "Interne"); bpy.ops.ed.undo_push(message="compo"); tourne(2.5); dit("a5", tous())
    lu("b5"); tourne(1); ok("le calque ajouté par l'autre dans la compo posée", len(E.suivis(bpy.data.scenes["Interne"])) == 4); dit("a6", tous()); lu("b6")
    ok("son commentaire arrive", [r["texte"] for r in RC.de(s)] == ["trop vite"]); bpy.data.objects.remove(ob("Solide")); tourne(1.5); dit("a7", tous()); lu("b7")
    # les deux changent le même calque au même moment : rien n'est perdu
    dit("a8"); ob("Texte").data.body = "Ana"; tourne(3); T = sorted(o.data.body for o in E.suivis(s).values() if o.type == "FONT")
    ok("les deux versions sont gardées", T == ["Ana", "Ben"], T); ok("l'autre porte le nom de son auteur", any("version de Ben" in o.name for o in s.objects)); dit("a9", tous()); lu("b9")
else:
    ses = entre("Ben", lu("code")); s = bpy.context.scene; dit("b_la"); lu("a1")
    ok("le geste arrive", tourne(4, lambda: abs(ob("Rectangle").location.x - 3) < 1e-4)); A.add_layer(kind="TEXT"); ob("Ellipse").location.y = 2; tourne(1.5); dit("b1"); lu("a2"); tourne(1)
    ok("l'annulation arrive", abs(ob("Rectangle").location.x) < 1e-4); ok("mon calque reste", any(o.type == "FONT" for o in s.objects)); dit("b2")
    a = lu("a3"); tourne(1); ok("même dossier", a == repr(etat()), (a, etat())); o = ob("Ellipse"); ok("le dossier tient ses calques", o.parent is not None and o.users_collection[0].name.startswith("Groupe"))
    c = o.users_collection[0]; c.name = "Renommé"; tourne(1.5); dit("b3"); a = lu("a4"); ok("dossier renommé", a == repr(etat()) and "Renommé" in a, a); c.name = "Groupe"; tourne(1.5); dit("b4")
    a = lu("a5"); tourne(1.5); ok("même compo posée", a == tous(), (a, tous()))
    bpy.context.window.scene = bpy.data.scenes["Interne"]; tourne(.3); A.add_layer(kind="RECT"); tourne(2.5); dit("b5"); a = lu("a6"); bpy.context.window.scene = s; tourne(1); ok("pareil partout", a == tous(), (a, tous()))
    RC.pose(s, R.neuf("trop vite", 3, "Ben")); tourne(1); dit("b6"); a = lu("a7"); tourne(1); ok("calque effacé", a == tous() and ob("Solide") is None, (a, tous())); dit("b7")
    lu("a8"); ob("Texte").data.body = "Ben"; a = lu("a9"); tourne(1); ok("même rangement après le conflit", a == tous(), (a, tous())); dit("b9")
fini()
