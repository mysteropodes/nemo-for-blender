# L'aperçu d'un film monté : des compos posées l'une après l'autre. Nos moteurs n'ouvrent que celles qui se voient, celle que filme sa caméra va à Blender, et les images sont celles de Blender
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import apercu_moteur as AM, comp_layer as cl, film_marques, folder_time, lit_posees, mattes, moteur_2d
K, DUREES = {}, {"Un": (0, 3), "Deux": (4, 9), "Filmee": (10, 12), "Trois": (13, 15)}
def neuve(n, mode="2D"):
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT", preset="CUSTOM", width=480, height=270, fps=25, seconds=1, color=(.1, .1, .12), mode=mode, comp_name=n)
    K[n] = S(); S().eevee.taa_samples = 8
def contenu(i):
    """Ce qui dépend du temps de la compo posée : clés, opacité, durée d'un calque, cache animé et sa durée"""
    a = ajoute("RECT", f"Carre {i}", color=(.9, .3 * i, .1), s=.3); bouge(a, "location", (0, (-6, 1, 0)), (12, (6, 1, 0)))
    b = ajoute("ELLIPSE", f"Rond {i}", color=(.1, .8, .5), y=-2, s=.3); opa(b, (0, 0), (10, 100)); plage(ajoute("RECT", f"Bref {i}", color=(1, 1, 0), x=5, y=3, s=.1), 3, 5)
    c = ajoute("SOLID", f"Montre {i}", color=(.2, .4, 1)); c.scale = (.6, .5, 1); x = ajoute("ELLIPSE", f"Cache {i}", s=.4); bouge(x, "location", (0, (-4, 0, 0)), (12, (4, 0, 0))); opa(x, (0, 20), (12, 100)); mattes.give(bpy.context, c, x)
def origines():
    AG.reglages().apercu = True; AG.REPOS = 1e9; C["la"] = moteur_2d.bibliotheque() is not None
    for i, n in enumerate(("Un", "Deux", "Trois")): neuve(n); contenu(i)
    neuve("Filmee", "3D"); me = bpy.data.meshes.new("Cube"); me.from_pydata([(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)], [], [(0, 1, 2, 3)]); S().collection.objects.link(bpy.data.objects.new("Cube", me))
def film():
    neuve("Film"); ajoute("SOLID", "Fond", color=(.1, .3, .7)).scale = (.9, .9, 1); s = S(); s.frame_start, s.frame_end = 0, 15; s.render.preview_pixel_size = "1"
    for n, (a, b) in DUREES.items():
        with vue(): k = K["k " + n] = cl.place(bpy.context, K[n])
        k.ak_duree, k.ak_entree, k.ak_sortie = True, a, b
    k = K["k Deux"]; folder_time.off(k, s); folder_time.on(k, s, [(0, 12), (15, 0)]); k.ak_duree, k.ak_entree, k.ak_sortie = True, *DUREES["Deux"]; ok("l'une joue à l'envers, une autre est filmée", "ak_remap" in k and film_marques.FILM in K["k Filmee"]); W().view_layer.update()
def compte():
    """Qui a dessiné chaque image, et ce que nos moteurs avaient ouvert"""
    f = AM.prend; C["par"] = {}; C["lus"] = {}
    def prend(s, at, n, texture):
        t = f(s, at, n, texture); c = AM._la["compo"]; C["par"][n] = t is not None
        if t is not None: C["lus"][n] = {o.name.split(".")[0] for o in c.calques_kit}
        return t
    AM.prend = prend
def ouvre(): AM._couts.clear(); AM.seance(S(), True); C["par"].clear(); prises([0])
def ouvert(): return not C["la"] or any(m is not None for m in AM._moteurs.values()) or AM._la["panne"]
def compare():
    if not C["la"]: ok("pas de moteur ici", not AM.permis(S())); return
    s = S(); F = [0, 2, 4, 6, 9, 11, 13, 15, 8, 1]; a = s.frame_current, len(bpy.data.objects); C["par"].clear(); C["lus"].clear(); g = prises(F)
    ok("nos moteurs dessinent toutes les parties, sauf celle que filme sa caméra", C["par"] == {f: f != 11 for f in F}, (C["par"], AM.raison(s), AM._la["panne"]))
    lus = {f: {n for i, n in enumerate(("Un", "Deux", "Trois")) if f"Carre {i}" in C["lus"].get(f, ())} for f in F}
    ok("ils n'ouvrent que ce qui se voit", lus == {f: {n for n, (x, y) in DUREES.items() if x <= f <= y} - {"Filmee"} for f in F}, lus)
    ok("le film est comme avant", a == (s.frame_current, len(bpy.data.objects)), a)
    AG.reglages().apercu_moteur = False; b = prises(F, 4 if logiciel() else 16); AG.reglages().apercu_moteur = True
    for f in F:
        d = np.abs(g[f] - b[f]).max(2); net = float(np.abs(flou((g[f] - b[f]) / 255)).max() * 255); garde_image(f"moteur_{f}", g[f]); garde_image(f"blender_{f}", b[f])
        ok(f"image {f} : celle de Blender", d.mean() < 3 and net < (32 if logiciel() else 24), ("moyen", round(float(d.mean()), 2), "net", round(net), "max", int(d.max())))
def remplit():
    n = remplis(8); ok("rempli : la barre est pleine", n == 16 and bonnes(AG.plan(S())) == 16, (n, AM._la["panne"]))
def avance():
    """Chaque compo posée a sa propre heure, qui change à chaque image : ce n'est pas une retouche, et la tête se retire aussitôt"""
    s = S(); ok("le plan est su", AG.su(s) is not None); f = s.frame_current; s.frame_set(9 if f != 9 else 2); bpy.context.view_layer.update()
    ok("à une autre image, sans rien relire, il l'est encore", AG.su(s) is not None); s.frame_set(f)
fin = [rien] * 3
lance([origines, rien, film, *fin, recadre, *fin, compte, ouvre, quand(ouvert, 1, 60), calme, compare, *fin, remplit, avance], .2)
