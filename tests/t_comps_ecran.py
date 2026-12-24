"""Avec fenêtre : tirer une compo du panneau Projet dans la timeline et dans la vue, la déplier, régler dedans, l'ouvrir d'un double-clic, revenir, annuler."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import reperes
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, comp_lien, comp_ui, folders, folders_ops, layers, precomp
Q = []; pas = lambda *F: Q.extend(F); D = bpy.data; NM = tl_places.NAME + 25
def lay(k, n, color, x, y, s):
    with vue(): bpy.ops.nemo_kit.add_layer(kind=k, color=color)
    o = bpy.context.view_layer.objects.active; o.name = n; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; return o
def cree():
    H = S(); H.name = "Film"; H.frame_start, H.frame_end = 1, 100; lay("SOLID", "Fond", (.03, .05, .12), 0, 0, 1)
    B = D.scenes.new("Logo"); comp.setup(B, 1100, 700, 25, 4, (0, 0, 0), "2D", 1); B.ak_timeline = True; W().scene = B
    a = lay("RECT", "Carré", (1, .25, .2), -2.6, .6, .5); b = lay("ELLIPSE", "Rond", (.15, .5, 1), 2.4, .6, .5); t = lay("TEXT", "Mot", (1, .85, .2), 0, -2.2, 1.6)
    for f, v in ((1, -4), (60, 1)): a.location.x = v; a.keyframe_insert("location", index=0, frame=f)
    for f, v in ((1, 0), (60, 1.57)): a.rotation_euler.z = v; a.keyframe_insert("rotation_euler", index=2, frame=f)
    T.give_span(b, B); T.set_span(b, 15, 80); layers.sync_stack(B); W().scene = H; H.frame_set(30); T.redraw()
def bouton(nom):
    """Milieu de la ligne d'une compo dans le panneau Projet"""
    r, u = G("NLA_EDITOR", "UI"), 20 * bpy.context.preferences.system.ui_scale; L = [s for s in D.scenes if not reperes.backstage(s)]
    return r.x + 70, r.y + r.height - HAUT[0] - u * .97 * L.index(D.scenes[nom])
HAUT = [135]
def ligne_(nom, k=0):
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): b = next(b for b in folders_ops.blocks(bpy.context) if comp_lien.title(b[2]) == nom or b[2].name == nom)
    return r.x, (r.y + (b[0] + b[1]) / 2) + k * (b[0] - b[1])
X = lambda f: G("DOPESHEET_EDITOR", "WINDOW").x + T.x_of(G("DOPESHEET_EDITOR", "WINDOW"), f)
def porte(nom, x, y):
    """Prend une compo dans Projet, la porte jusqu'à x, y sans lâcher"""
    a, b = bouton(nom); return [lambda: (ev(a - 5, b), ev(a, b)), lambda: ev(a, b, "LEFTMOUSE", "PRESS"), *[(lambda q=q: ev(a + (x - a) * q / 5, b + (y - b) * q / 5)) for q in range(1, 6)], rien]
def lache(x, y): return lambda: ev(x, y, "LEFTMOUSE", "RELEASE")
def H(): return D.scenes["Film"]
def corps(k): return {comp_lien.title(o): o for o in cl.every(cl.scan(H(), k))}
def dans():
    x, y = ligne_("Fond", .4); return porte("Logo", X(20), y) + [shot("glisse_timeline"), lache(X(20), y), rien, rien, rien]
def dansvue():
    r = G("VIEW_3D", "WINDOW"); x, y = r.x + r.width * .72, r.y + r.height * .35; return porte("Logo", x, y) + [shot("glisse_vue"), lache(x, y), rien, rien, rien]
def plie(nom): x, y = ligne_(nom); clic(x + T.px(tl_places.TWIRL), y)
def double(nom):                                           # Blender ne simule pas les doubles clics : on change le second appui, comme t_precomp
    import bl_ext.user_default.nemo_kit.mouse as m
    from types import SimpleNamespace as NS
    k = next(v for v in vars(m).values() if isinstance(v, type) and hasattr(v, "dossier")); f = k.dossier
    def g(self, context, e, *a):
        k.dossier = f; return f(self, context, NS(value="DOUBLE_CLICK", shift=False, oskey=False, ctrl=False, alt=False, mouse_region_x=e.mouse_region_x, mouse_region_y=e.mouse_region_y, type=e.type), *a)
    k.dossier = g; x, y = ligne_(nom); clic(x + T.px(NM), y)
U = lambda: cl.uses(H())
def drag_mot():
    k = U()[0]; m = corps(k)["Mot"]
    with vue(): T.pick(bpy.context, [m])
    m.location.y = -1.2; m.update_tag()
P = [esc, esc, cree, rien, rien, rien]
pas(*P, geste(dans), lambda: ok("tirée de Projet dans la timeline : posée, à l'image du curseur", len(U()) == 1 and abs(U()[0].ak_entree - 20) <= 1 and not folders_ops.drop, [(k.name, k.ak_entree, k.ak_sortie) for k in U()]), lambda: ok("au-dessus de Fond", [n[1].name for n in folders.tree(H())][:2] == ["Logo", "Fond"], [n[1].name for n in folders.tree(H())]), shot("posee"))
pas(geste(dansvue), lambda: ok("tirée dans la vue : posée à cet endroit", len(U()) == 2 and any(k.location.x > 1 and k.location.y < -.5 for k in U()), [tuple(k.location) for k in U()]))
pas(lambda: plie("Logo"), rien, rien, lambda: ok("dépliée comme un dossier", D.collections["Logo"].ak_ouvert), shot("depliee"))
pas(drag_mot, rien, rien, rien, rien, rien, rien, lambda: ok("réglée sur place : partout, sans rien faire d'autre", all(abs(o.location.y + 1.2) < 1e-4 for o in D.objects if comp_lien.title(o) == "Mot"), [(o.name, round(o.location.y, 2)) for o in D.objects if comp_lien.title(o) == "Mot"]), shot("reglee"))
pas(lambda: touche("Z", oskey=True), rien, rien, rien, rien, rien)
pas(lambda: double("Logo"), rien, rien, rien, lambda: ok("double-clic : ouverte dans son onglet", W().scene.name == "Logo", W().scene.name), shot("ouverte"))
pas(lambda: setattr(D.objects["Rond"], "location", (2.4, -.4, D.objects["Rond"].location.z)), rien, lambda: bpy.ops.nemo_kit.comp(do="BACK"), rien, rien, rien, lambda: ok("retour, changement visible", W().scene.name == "Film" and all(abs(corps(k)["Rond"].location.y + .4) < 1e-4 for k in U()), W().scene.name), shot("retour"))
def seule():
    with vue(): bpy.ops.nemo_kit.comp("EXEC_DEFAULT", True, do="PLACE", name="Logo")
N = []
pas(lambda: N.append(len(U())), seule, rien, rien, rien, rien, rien, lambda: ok("ajoutée par le menu", len(U()) == N[0] + 1), lambda: touche("Z", oskey=True), rien, rien, rien, rien, lambda: ok("Cmd+Z retire la compo posée", len(U()) == N[0] and len(H().objects) > 3, (N, len(U()))), lambda: touche("Z", oskey=True, shift=True), rien, rien, rien, rien, lambda: ok("Cmd+Maj+Z la remet", len(U()) == N[0] + 1, len(U())), lambda: touche("Z", oskey=True), rien, rien, rien)
def boucle(): W().scene = D.scenes["Logo"]
pas(boucle, rien, rien, geste(lambda: porte("Film", *(lambda q: (q[0] + 200, q[1]))(ligne_("Mot"))) + [shot("boucle"), lache(ligne_("Mot")[0] + 200, ligne_("Mot")[1]), rien, rien]), lambda: print("TENUE", comp_ui._taken, flush=True), lambda: ok("boucle refusée à la souris", comp_ui._taken == [""] and not cl.uses(D.scenes["Logo"]) and W().scene.name == "Logo"))
pas(geste(lambda: (lambda b: [lambda: ev(b[0] - 4, b[1]), lambda: ev(*b), lambda: ev(*b, "LEFTMOUSE", "PRESS"), rien, lambda: ev(*b, "LEFTMOUSE", "RELEASE"), rien, rien, rien])(bouton("Film"))), lambda: ok("simple clic dans Projet : l'ouvre", W().scene.name == "Film", W().scene.name), rien, shot("fin"))
pas(lambda: N.__setitem__(0, len(U())), geste(dansvue), lambda: ok("après ce clic, on tire encore du premier coup", len(U()) == N[0] + 1, len(U())))
deroule(Q)
