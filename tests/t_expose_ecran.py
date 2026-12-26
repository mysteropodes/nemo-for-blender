"""Avec fenêtre : le volet « Réglages exposés ». Proposer, exposer, régler trois exemplaires, une variante, l'animer, ranger la liste. Les captures se regardent."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, comp_lien, expose as ex, expose_habit as eh, expose_ui as eu, footage, layers, panes, precomp
GARDE = "Titre|Prix"                                    # les noms des calques servent aussi d'arguments à regle()
D = bpy.data; X = bpy.ops.nemo_kit; Q = []; pas = lambda *F: Q.extend(F); H = lambda: D.scenes["Film"]; B = lambda: D.scenes["Etiquette"]; U = lambda: cl.uses(H()); att = [rien] * 6
def etape(nom):
    """Un geste pose son étape d'annulation ; un script doit le faire lui-même, sinon Annuler ne trouve que des accords et remonte jusqu'au début"""
    with vue(): bpy.ops.ed.undo_push(message=nom)
def lay(k, n, color, x, y, s):
    with vue(): X.add_layer(kind=k, color=color)
    o = bpy.context.view_layer.objects.active; o.name = n; o.ak_scale_free = True; o.scale = (*s, 1); o.location.x, o.location.y = x, y; return o
def cree():
    s = S(); s.name = "Film"; s.frame_start, s.frame_end = 1, 100; lay("SOLID", "Fond", (.02, .03, .07), 0, 0, (1, 1))
    b = D.scenes.new("Etiquette"); comp.setup(b, 700, 300, 25, 4, (0, 0, 0), "2D", 1); b.ak_timeline = True; W().scene = b
    lay("RECT", "Carton", (.03, .05, .16), 0, 0, (1.55, .55)); lay("RECT", "Barre", (1, .2, .05), -2.95, 0, (.06, .55)); t = lay("TEXT", "Titre", (1, 1, 1), .2, .55, (.9, .9)); t.data.body = "Nom du produit"
    u = lay("TEXT", "Prix", (1, .2, .05), .2, -.65, (1.1, 1.1)); u.data.body = "19 €"; layers.sync_stack(b)
    with vue(): bpy.ops.object.select_all(action="DESELECT")
    etape("Le décor")
def propose():
    with vue(): [X.expose("EXEC_DEFAULT", True, many=d) for _k, _n, d in list(eu.proposed(B()))]
def pose():
    W().scene = H()
    with vue(): K = [cl.place(bpy.context, B(), at=(0, y)) for y in (3, 0, -3)]
    T.redraw(); choisit(1); etape("Trois exemplaires")
def choisit(i):
    with vue(): T.pick(bpy.context, [U()[i]])
def regle(i, **V):
    def f():
        k = U()[i]
        for e in B().ak_expose:
            if e.nom in V: eh.give(k, e, V[e.nom])
        choisit(i); etape("Régler")
    return f
def garde(n):
    def f():
        with vue(): X.variante("EXEC_DEFAULT", True, do="KEEP", name=n)
    return f
def fait(do, i):
    def f():
        with vue(): X.variante("EXEC_DEFAULT", True, do=do, i=i)
    return f
def range_():
    E = {e.nom: e for e in B().ak_expose}; E["Titre"].groupe = E["Prix"].groupe = "Textes"
    with vue(): X.expose("EXEC_DEFAULT", True, layer=corps(1)["Carton"].name, path=ex.OPA)
def dit(i, nom): return U()[i].get(ex.key(next(e for e in B().ak_expose if e.nom == nom)))      # ce que l'exemplaire dit de ce réglage
def corps(i): return {comp_lien.title(o): o for o in cl.every(cl.scan(H(), U()[i]))}
def anime():
    k = U()[1]; e = next(e for e in B().ak_expose if e.genre == "COL"); p = ex.path(e); H().frame_set(1); k.keyframe_insert(p, frame=1); k[ex.key(e)][0], k[ex.key(e)][2] = .1, 1; k.keyframe_insert(p, frame=60); H().frame_set(30)
    with vue(): T.show(k, set(T.shown(k)) | set(ex.paths(k)))
    etape("Une couleur animée")
def droite(): panes.show(bpy.context, "Propriétés", "R")
def ouvre():
    W().scene = B()
    with vue(): bpy.ops.object.select_all(action="DESELECT")
def menu(nom):
    def f():
        r = next(r for a in W().screen.areas if panes.side_of(a) == "R" for r in a.regions if r.type == "UI"); ev(r.x + r.width * .5, r.y + r.height * .55)
        with bpy.context.temp_override(window=W(), area=next(a for a in W().screen.areas if panes.side_of(a) == "R"), region=r): bpy.ops.wm.call_menu(name=nom)
    return f
pas(esc, esc, cree, droite, *att, lambda: ok("proposés : deux textes, une couleur partagée", [k for k, _n, _d in eu.proposed(B())] == ["TXT", "TXT", "COL"], [n for _k, n, _d in eu.proposed(B())]), shot("ex_1_proposes"), propose, *att, shot("ex_2_liste"))
pas(pose, droite, *att, *att, lambda: ok("trois exemplaires, chacun ses réglages", len(U()) == 3 and all("ak_rg1" in k for k in U()), [list(k.keys())[-6:] for k in U()]), shot("ex_3_choisi"))
pas(regle(0, Titre="Chaise longue", Prix="49 €"), *att, regle(2, Titre="Lampe", Prix="35 €"), *att, regle(1, Titre="Grande table", Orange=[.05, .75, .3, 1], Rouge=[.05, .75, .3, 1]), *att, lambda: ok("chacun son texte", [corps(i)["Titre"].data.body for i in range(3)] == ["Chaise longue", "Grande table", "Lampe"] and D.objects["Titre"].data.body == "Nom du produit", [corps(i)["Titre"].data.body for i in range(3)]), shot("ex_4_regles"))
pas(garde("Printemps"), *att, lambda: choisit(2), rien, fait("WEAR", 0), *att, lambda: ok("variante posée sur un autre", corps(2)["Titre"].data.body == "Grande table", corps(2)["Titre"].data.body), shot("ex_5_variante"), lambda: touche("Z", oskey=True), *att, *att, lambda: ok("Cmd+Z : l'exemplaire et le calque reviennent ensemble", corps(2)["Titre"].data.body == "Lampe" and dit(2, "Titre") == "Lampe", (corps(2)["Titre"].data.body, dit(2, "Titre"))), lambda: touche("Z", oskey=True, shift=True), *att, *att, lambda: ok("Cmd+Maj+Z", corps(2)["Titre"].data.body == "Grande table" and dit(2, "Titre") == "Grande table", (corps(2)["Titre"].data.body, dit(2, "Titre"))), lambda: ok("rien en suspens", not cl.owed(H())))
pas(lambda: choisit(1), range_, *att, *att, anime, *att, shot("ex_6_groupes_cles"), menu("AK_MT_variantes"), *att, shot("ex_7_menu"), esc, rien, ouvre, *att, *att, shot("ex_8_original"))
def au_champ():
    """La valeur tapée dans un vrai champ : Blender l'écrit, et pose la clé si le réglage est animé"""
    W().scene = H(); choisit(1)
pas(au_champ, *att, shot("ex_9_fin"))
deroule(Q)
