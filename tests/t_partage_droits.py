"""Travailler à plusieurs : images, dessins, une panne réparée, et un invité qui ne peut que commenter. Deux Blender"""
import contextlib, io, sys, os; sys.path.insert(0, os.path.dirname(__file__))
from a_deux import *
import porte
from bl_ext.user_default.nemo_kit import footage, remarques as R, remarques_compo as RC
texte = lambda: next(o for o in bpy.context.scene.objects if o.type == "FONT")              # il porte le nom de ce qu'il dit
if HOTE:
    compo(640, 360); A.add_layer(kind="RECT"); s = bpy.context.scene
    im = bpy.data.images.new("x", 300, 200); im.filepath_raw = P = os.path.join(D, "photo.png"); im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    ses = PS.partage("Ana", box=False); fo = next(os.path.join(d, x) for d, _s, L in os.walk(bpy.utils.system_resource("DATAFILES")) for x in sorted(L) if x.lower().endswith((".ttf", ".otf", ".woff2"))); PO = os.path.join(D, "Titre essai" + os.path.splitext(fo)[1])
    with open(fo, "rb") as f, open(PO, "wb") as g: g.write(f.read())
    A.add_layer(kind="TEXT"); texte().data.font = bpy.data.fonts.load(PO); perdue = bpy.data.images.new("p", 8, 8); perdue.filepath_raw = PP = os.path.join(D, "disparue.png"); perdue.file_format = "PNG"; perdue.save(); bpy.data.images.remove(perdue)
    footage.add_image(bpy.context, PP); os.remove(PP); dit("code", ses.codes["modifier"]); dit("code2", ses.codes["commenter"]); lu("b_la"); RC.pose(s, R.neuf("pendant l'arrivée", 1, "Ana"))
    footage.add_image(bpy.context, P); tourne(1.5); dit("a1", repr(etat())); lu("b1"); tourne(1)
    ok("le dessin arrive", any(sum(len(f.drawing.strokes) for l in o.data.layers for f in l.frames) == 1 for o in s.objects if o.type == "GREASEPENCIL"))
    ob("Rectangle").name = "Fond bleu"; tourne(1.5); dit("a2"); lu("b2"); tourne(1)
    ok("la police revient telle quelle", bpy.path.abspath(texte().data.font.filepath) == PO, texte().data.font.filepath); ok("le texte changé par l'invité", texte().data.body == "Salut")
    ok("un fichier introuvable garde son chemin", any(bpy.path.abspath(i.filepath) == PP for i in bpy.data.images), [i.filepath for i in bpy.data.images])
    A.add_layer(kind="ELLIPSE"); tourne(3); dit("a3", repr(etat())); lu("b3"); lu("b4"); tourne(1)
    ok("celui qui commente ne change rien", abs(ob("Fond bleu").location.x) < 1e-4); ok("son commentaire arrive", [r["texte"] for r in RC.de(s)] == ["pendant l'arrivée", "vu"], [r["texte"] for r in RC.de(s)]); ok("les autres restent", PS.ouverte() is ses)
else:
    ses = entre("Ben", lu("code")); dit("b_la"); a = lu("a1")
    lit = lambda: any(i.filepath.startswith(ses.medias.dossier) and i.size[0] == 300 for i in bpy.data.images)
    ok("l'image arrive et se lit", tourne(5, lit), [i.filepath for i in bpy.data.images]); ok("même rangement", a == repr(etat()), (a, etat()))
    bpy.ops.object.grease_pencil_add(type="EMPTY"); o = bpy.context.object; l = o.data.layers[0] if o.data.layers else o.data.layers.new("L"); f = l.frames[0] if len(l.frames) else l.frames.new(1); f.drawing.add_strokes([4])
    for i, x in enumerate(f.drawing.strokes[0].points): x.position = (i, 0, 0); x.radius = .1
    o.data.update_tag(); tourne(2); dit("b1"); lu("a2"); tourne(1.5); ok("calque renommé", ob("Fond bleu") is not None)
    ok("la police arrive", texte().data.font.filepath.startswith(ses.medias.dossier), texte().data.font.filepath); ok("un fichier introuvable n'arrête pas les suivants", ses.medias.trop == ["disparue.png"] and not ses.manque and ses.cours is None, (ses.medias.trop, ses.manque, ses.cours))
    ok("un commentaire écrit pendant l'arrivée n'est pas perdu", [r["texte"] for r in RC.de(bpy.context.scene)] == ["pendant l'arrivée"])
    ok("seul le projet nettoyé est sur le disque", [x for x in os.listdir(ses.dossier) if "blend" in x and not x.startswith("recu")] == [os.path.basename(bpy.data.filepath)], os.listdir(ses.dossier))
    texte().data.body = "Salut"; tourne(1.5)
    # une erreur au milieu de l'accord : l'hôte redit la compo, personne n'est renvoyé
    vrai, n = partage_colis.apres, []
    def casse(*a):
        n.append(1)
        if len(n) == 1: raise RuntimeError("panne voulue par l'essai")
        return vrai(*a)
    partage_colis.apres = casse; j = io.StringIO()
    with contextlib.redirect_stderr(j): dit("b2"); a = lu("a3"); tourne(2)
    partage_colis.apres = vrai; ok("la panne se dit dans le journal, et elle seule", j.getvalue().count("Traceback") == 1 and "panne voulue" in j.getvalue(), j.getvalue()); ok("après une panne, tout se remet d'accord", len(n) > 1 and a == repr(etat()) and PS.ouverte() is ses, (len(n), a, etat())); dit("b3")
    PS.arrete(); ok("le projet reste ouvert après le départ", ob("Fond bleu") is not None)
    ses = entre("Léa", lu("code2")); ok("rôle", ses.role == "commenter"); ob("Fond bleu").location.x = 5; bpy.context.view_layer.update(); tourne(1.5); RC.pose(bpy.context.scene, R.neuf("vu", 3, "Léa")); tourne(.7)
    ses.role = "modifier"; ob("Fond bleu").location.x = 7; bpy.context.view_layer.update(); tourne(1.5)       # un kit trafiqué qui enverrait quand même
    ok("l'hôte met dehors celui qui triche", PS.ouverte() is None); dit("b4")
fini()
