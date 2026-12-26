"""Avec fenêtre : choisir dans l'image ce qu'une compo laisse régler, le tableau des copies avec une liste collée, l'étagère des modèles. Les captures se regardent."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, comp_lien, expose as ex, expose_choisir as ch, expose_habit as eh, expose_tableau as et, layers, modeles, modeles_ui, panes
GARDE = "Titre|Prix"
D = bpy.data; X = bpy.ops.nemo_kit; Q = []; pas = lambda *F: Q.extend(F); H = lambda: D.scenes["Film"]; B = lambda: D.scenes["Etiquette"]; U = lambda: cl.uses(H()); att = [rien] * 5
Z = os.path.join(OUT, "etagere"); os.makedirs(Z, exist_ok=True); [os.remove(os.path.join(Z, f)) for f in os.listdir(Z)]; modeles.dossier = lambda: Z        # l'étagère de l'essai, pas celle de la machine
def lay(k, n, color, x, y, s):
    with vue(): X.add_layer(kind=k, color=color)
    o = bpy.context.view_layer.objects.active; o.name = n; o.ak_scale_free = True; o.scale = (*s, 1); o.location.x, o.location.y = x, y; return o
def libre():
    with vue(): bpy.ops.object.select_all(action="DESELECT")
def cree():
    s = S(); s.name = "Film"; s.frame_start, s.frame_end = 1, 250; lay("SOLID", "Fond", (.02, .03, .07), 0, 0, (1, 1))
    b = D.scenes.new("Etiquette"); comp.setup(b, 640, 270, 25, 2, (0, 0, 0), "2D", 1); b.ak_timeline = True; W().scene = b
    lay("RECT", "Carton", (.03, .05, .16), 0, 0, (1.55, .55)); lay("RECT", "Barre", (1, .2, .05), -2.95, 0, (.06, .55)); t = lay("TEXT", "Titre", (1, 1, 1), .2, .45, (.42, .42)); t.data.body = "Nom du produit"
    u = lay("TEXT", "Prix", (1, .2, .05), .2, -.6, (.6, .6)); u.data.body = "19 €"; layers.sync_stack(b); libre()
    with vue(): bpy.ops.ed.undo_push(message="Le décor")
def la(nom):
    """Le milieu d'un calque, à l'écran"""
    r = G("VIEW_3D", "WINDOW"); o = D.objects[nom]; P = ch.coins(type("c", (), {"region": r, "region_data": A("VIEW_3D").spaces.active.region_3d}), o)
    return r.x + sum(p.x for p in P) / 4, r.y + sum(p.y for p in P) / 4
def survole(nom): return lambda: ev(*la(nom))
def choisir():
    with vue(): X.expose_choisir("INVOKE_DEFAULT")
def ouvre(op, **k):
    def f():
        r = G("VIEW_3D", "WINDOW"); ev(r.x + r.width // 2, r.y + r.height * .8)
        with vue(): getattr(X, op)("INVOKE_DEFAULT", **k)
    return f
def coche(nom, *P):
    def f():
        with vue(): X.expose("EXEC_DEFAULT", True, many=ch.json.dumps(["Etiquette", nom, [[o, p, -1] for o, p in P]]))
    return f
def pose():
    W().scene = H(); H().frame_set(20)
    with vue(): cl.place(bpy.context, B())
    T.redraw(); T.pick(bpy.context, U())
def colle(): bpy.context.window_manager.clipboard = "Titre\tPrix\nChaise longue\t49 €\nGrande table\t120 €\nLampe\t35 €\nVase\t18 €\nTapis\t75 €\n"
def nums(): return {e.nom: ex.key(e) for e in B().ak_expose}
pas(esc, esc, cree, lambda: panes.show(bpy.context, "Propriétés", "R"), *att, shot("mo_1_propose"))
pas(choisir, *att, survole("Carton"), rien, survole("Titre"), *att, lambda: ok("le calque sous la souris", ch.on() and ch._e["vise"] == "Titre", dict(ch._e)), shot("mo_2_survol"), lambda: ev(*la("Titre"), "LEFTMOUSE", "PRESS"), lambda: ev(*la("Titre"), "LEFTMOUSE", "RELEASE"), *att, shot("mo_3_menu"))
def souris(dx, dy):
    """Un point de la liste ouverte, compté depuis le clic, en points d'interface"""
    u = bpy.context.preferences.system.ui_scale; x, y = la("Titre"); return x + dx * u, y + dy * u
MENU = [float(v) for v in os.environ.get("AK_MENU", "45,-36").split(",")]
pas(geste(lambda: presse(*souris(*MENU))), *att, lambda: ok("coché d'un vrai clic", len(B().ak_expose) == 1, [(e.nom, e.genre) for e in B().ak_expose]), shot("mo_4_coche"), esc, *att, lambda: ok("la liste fermée, on choisit encore", ch.on()))
pas(coche("Titre", ("Titre", "TXT")), coche("Prix", ("Prix", "TXT")), coche("Police", ("Titre", "POL")), coche("Couleur", ("Barre", "COL"), ("Prix", "COL")), *att, survole("Barre"), *att, shot("mo_5_points"), esc, *att, lambda: ok("Échap finit", not ch.on()), libre, *att, shot("mo_6_liste"))
pas(pose, *att, *att, colle, lambda: ok("une copie", len(U()) == 1), ouvre("expose_liste", do="COLLE"), *att, shot("mo_7_coller"), lambda: touche("RET"), *att, *att, lambda: ok("cinq copies", len(U()) == 5 and sorted(k[nums()["Prix"]] for k in U()) == sorted(["49 €", "120 €", "35 €", "18 €", "75 €"]), [k.get(nums()["Prix"]) for k in U()]), lambda: ok("rangées sans se chevaucher", all(abs(a.location.x - b.location.x) > 6.3 or abs(a.location.y - b.location.y) > 2.6 for i, a in enumerate(U()) for b in U()[:i]), [tuple(k.location) for k in U()]), shot("mo_8_copies"))
pas(ouvre("expose_tableau"), *att, shot("mo_9_tableau"), lambda: touche("ESC"), *att, lambda: T.pick(bpy.context, [U()[2]]), *att, shot("mo_10_copie"))
def garde():
    with vue(): X.modele_garde("EXEC_DEFAULT", name="Étiquette de prix")
def garde2():
    W().scene = H(); libre()
    with vue(): X.modele_garde("EXEC_DEFAULT", name="Cinq étiquettes")
pas(garde, *att, garde2, *att, lambda: panes.show(bpy.context, "Modèles", "R"), *att, lambda: ok("deux modèles, chacun son image", len(modeles.tous()) == 2 and all(os.path.isfile(modeles.fichier(d["id"], ".png")) and modeles_ui.image(d) for d in modeles.tous()), modeles.tous()), shot("mo_11_modeles"))
deroule(Q)
