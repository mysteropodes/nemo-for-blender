# L'aperçu d'une compo qui en montre une autre « par sa caméra » : il se garde, il est pareil à la vue, et toucher à la compo filmée refait ses images
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import comp_layer as cl, comp_lien, film_marques, film_vue, filmed
N, K = 16, {}; L = 480 if logiciel() else 1920      # une image gardée n'est jamais plus grande que sa compo : trop petite pour la fenêtre, elle serait agrandie, et ses bords plus doux que ceux de la vue
def noeud(x, t): return next(n for n in x.node_tree.nodes if n.type == t)
def neuve(n, mode):
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT", preset="CUSTOM", width=L, height=L * 9 // 16, fps=25, seconds=1, color=(.1, .1, .12), mode=mode, comp_name=n)
    K[n] = S(); S().eevee.taa_samples = 8
def origine():
    """Un cube qui tourne et avance sous une lampe"""
    AG.reglages().apercu = True; AG.REPOS = 1e9; neuve("Origine", "3D"); s = S()
    me = bpy.data.meshes.new("Cube"); v = [(x, y, z) for x in (-1.5, 1.5) for y in (-1.5, 1.5) for z in (-1.5, 1.5)]
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); o = K["cube"] = bpy.data.objects.new("Cube", me); s.collection.objects.link(o)
    m = bpy.data.materials.new("Rouge"); m.use_nodes = True; noeud(m, "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (.8, .1, .05, 1); me.materials.append(m)
    for f, x in ((0, -3), (N - 1, 3)):
        o.location.x = x; o.rotation_euler = (.4, .5 + f * .1, 0); o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
    l = bpy.data.objects.new("Lampe", bpy.data.lights.new("Lampe", "POINT")); l.data.energy = 3000; l.location = (3, 3, 6); s.collection.objects.link(l); K["lampe"] = l
def pose():
    neuve("Hote", "2D"); ajoute("SOLID", "Derriere", color=(.1, .3, .7)).scale = (.5, 1, 1)
    with vue(): k = K["k"] = cl.place(bpy.context, K["Origine"])
    ok("montrée par sa caméra", film_marques.FILM in k); s = S(); s.frame_start, s.frame_end = 0, N - 1
    k.ak_duree, k.ak_entree, k.ak_sortie = True, 0, 11; k.scale = (.8, .8, 1); W().view_layer.update()
def quatre():
    p = AG.plan(S()); ok("la compo se garde", bool(p))
    if p: n = len({p[1][f] for f in range(12)}); ok("douze images différentes", n == 12, n)
def remplit():
    film_vue._look["fine"] = True; C["avant"] = dict(film_vue._look); n = remplis(8, [0, 5, 9, 14]); ok("rempli : la barre est pleine", n == N and bonnes(AG.plan(S())) == N, n)
    ok("la vue n'a rien à refaire", not film_vue._look["stale"] and film_vue._look["fine"]); K["cles"] = dict(AG.plan(S())[1])
def encore(): pause(); ok("rien n'a bougé : tout reste gardé", dict(AG.plan(S())[1]) == K["cles"])
def change(q, f):
    """Ce qui change dans la compo filmée, ou chez elle, refait ses images, et elles seules"""
    def va(): K["cles"] = dict(AG.plan(S())[1]); f(); W().view_layer.update(); AG.geste()
    def juge():
        p = AG.plan(S()); D = [x for x in range(N) if p[1][x] != K["cles"][x]]; ok("refait ses images, " + q, set(range(12)) <= set(D), D); remplis(8, [5]); verdict(q, [5], 8)
    return [va, rien, rien, calme, rien, rien, juge]
def reflet(o): return next(x for x in S().objects if comp_lien.source(x) == o)
def lampe(): reflet(K["lampe"]).data.energy = 300
def decor():
    w = bpy.data.worlds.new("Vert"); w.use_nodes = True; noeud(w, "BACKGROUND").inputs[0].default_value = (0, .5, 0, 1); K["Origine"].world = w
def decor2(): noeud(K["Origine"].world, "BACKGROUND").inputs[0].default_value = (.5, .5, 0, 1)
def cube(): reflet(K["cube"]).scale = (1, 2, 1)
def compte_films():
    f = film_vue.expose; C["filmees"] = []; film_vue.expose = lambda *a: (C["filmees"].append(1), f(*a))[1]
def plein(): AG.vide(); remplis(8)                       # les jugements d'avant ont vidé la réserve des compos filmées, pas celle du film
def dessous(): bpy.data.objects["Derriere"].location.y = 1; W().view_layer.update(); AG.geste()
def resservie():
    """On n'a touché qu'au reste du film : la compo filmée ressert telle quelle, et l'image est juste"""
    C["filmees"].clear(); n = remplis(8, [0, 5, 9]); ok("seul le fond a bougé : la compo filmée n'est pas refaite", n == N and not C["filmees"], (n, len(C["filmees"]))); verdict("fond déplacé", [0, 5, 9], 8); ok("sans elle en réserve, elle est refilmée", len(C["filmees"]) > 0, len(C["filmees"]))
def lit(): AL.joue(bpy.context)
def fini(): d = AL.dernier; ok("la lecture montre ses images", d.get("montrees", 0) > 5, d)
def seul(): AG.vide(); S().frame_set(6); AG.REPOS = .3
def vus(): ok("la barre se remplit toute seule", len(AG.pretes(S())) > 3, len(AG.pretes(S()))); AG.REPOS = 1e9
calme_ = [rien] * 4
fait = quand(lambda: film_vue._look.get("fine") and not film_vue._look["stale"], 2, 40)
lance([origine, rien, pose, *calme_, recadre, *calme_, fait, calme, quatre, remplit, *calme_, encore, *comparaison(5, "filmee"), *comparaison(9, "filmee"), *comparaison(14, "sans elle"),
       *change("lampe", lampe), *change("decor", decor), *change("couleur du decor", decor2), *change("objet", cube), *comparaison(5, "apres"), plein, compte_films, dessous, rien, rien, calme, rien, rien, resservie, lit, *[rien] * 8, AL.arrete, rien, rien, fini, seul, quand(lambda: len(AG.pretes(S())) > 3, 1, 120), vus], .25)
