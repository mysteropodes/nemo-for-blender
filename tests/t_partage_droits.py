"""Travailler à plusieurs : images, dessins, une panne réparée, et un invité qui ne peut que commenter. Deux Blender"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from a_deux import *
from bl_ext.user_default.nemo_kit import footage, remarques as R, remarques_compo as RC
if HOTE:
    compo(640, 360); A.add_layer(kind="RECT"); s = bpy.context.scene
    im = bpy.data.images.new("x", 300, 200); im.filepath_raw = P = os.path.join(D, "photo.png"); im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    ses = PS.partage("Ana", box=False); dit("code", ses.codes["modifier"]); dit("code2", ses.codes["commenter"]); lu("b_la")
    footage.add_image(bpy.context, P); tourne(1.5); dit("a1", repr(etat())); lu("b1"); tourne(1)
    ok("le dessin arrive", any(sum(len(f.drawing.strokes) for l in o.data.layers for f in l.frames) == 1 for o in s.objects if o.type == "GREASEPENCIL"))
    ob("Rectangle").name = "Fond bleu"; tourne(1.5); dit("a2"); lu("b2")
    A.add_layer(kind="ELLIPSE"); tourne(3); dit("a3", repr(etat())); lu("b3"); lu("b4"); tourne(1)
    ok("celui qui commente ne change rien", abs(ob("Fond bleu").location.x) < 1e-4); ok("son commentaire arrive", [r["texte"] for r in RC.de(s)] == ["vu"]); ok("les autres restent", PS.ouverte() is ses)
else:
    ses = entre("Ben", lu("code")); dit("b_la"); a = lu("a1")
    lit = lambda: any(i.filepath.startswith(ses.medias.dossier) and i.size[0] == 300 for i in bpy.data.images)
    ok("l'image arrive et se lit", tourne(5, lit), [i.filepath for i in bpy.data.images]); ok("même rangement", a == repr(etat()), (a, etat()))
    bpy.ops.object.grease_pencil_add(type="EMPTY"); o = bpy.context.object; l = o.data.layers[0] if o.data.layers else o.data.layers.new("L"); f = l.frames[0] if len(l.frames) else l.frames.new(1); f.drawing.add_strokes([4])
    for i, x in enumerate(f.drawing.strokes[0].points): x.position = (i, 0, 0); x.radius = .1
    o.data.update_tag(); tourne(2); dit("b1"); lu("a2"); tourne(1.5); ok("calque renommé", ob("Fond bleu") is not None)
    # une erreur au milieu de l'accord : l'hôte redit la compo, personne n'est renvoyé
    vrai, n = partage_colis.apres, []
    def casse(*a):
        n.append(1)
        if len(n) == 1: raise RuntimeError("panne voulue par l'essai")
        return vrai(*a)
    partage_colis.apres = casse; dit("b2"); a = lu("a3"); tourne(2); partage_colis.apres = vrai
    ok("après une panne, tout se remet d'accord", len(n) > 1 and a == repr(etat()) and PS.ouverte() is ses, (len(n), a, etat())); dit("b3")
    PS.arrete(); ok("le projet reste ouvert après le départ", ob("Fond bleu") is not None)
    ses = entre("Léa", lu("code2")); ok("rôle", ses.role == "commenter"); ob("Fond bleu").location.x = 5; bpy.context.view_layer.update(); tourne(1.5); RC.pose(bpy.context.scene, R.neuf("vu", 3, "Léa")); tourne(.7)
    ses.role = "modifier"; ob("Fond bleu").location.x = 7; bpy.context.view_layer.update(); tourne(1.5)       # un kit trafiqué qui enverrait quand même
    ok("l'hôte met dehors celui qui triche", PS.ouverte() is None); dit("b4")
fini()
