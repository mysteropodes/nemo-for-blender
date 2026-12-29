"""Avec fenêtre : les vignettes des compos du panneau Projet. Chacune montre sa compo, se refait quand la compo change, et la mémoire ne monte pas avec leur nombre."""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import apercu_cles as AC, comp, projet_vignettes as V

D, N = bpy.data, 8
V.REST = .05
nom = "Plan {}".format
cles = ["C:" + nom(i) for i in range(1, N + 1)]
teinte = lambda i: ((1, 0, 0), (0, 1, 0), (0, 0, 1))[i % 3]
VUES, MEM = {}, {}


def memoire():
    """Ce que Blender occupe, en Mo (Linux ; ailleurs, on ne compte que les vues gardées)"""
    try:
        with open("/proc/self/statm") as f: return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1e6
    except OSError: return 0


def peint(i, rgb):
    n = D.materials["M%d" % i].node_tree.nodes["E"]
    n.inputs[0].default_value = (*rgb, 1)


def cree():
    S().name = nom(1)
    for i in range(1, N + 1):
        s = S() if i == 1 else D.scenes.new(nom(i))
        if i > 1: comp.setup(s, 640, 360, 25, 4, (0, 0, 0), "2D", 1)
        me, m = D.meshes.new("Carton"), D.materials.new("M%d" % i)
        t = m.node_tree; t.nodes.clear()
        e, o = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeOutputMaterial"); e.name = "E"; t.links.new(e.outputs[0], o.inputs[0]); peint(i, teinte(i))
        me.from_pydata([(x, y, z) for x in (-.4, .4) for y in (-.4, .4) for z in (-.4, .4)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        me.materials.append(m); s.collection.objects.link(D.objects.new("Carton", me))


def milieu():
    """Pendant un dessin : la couleur au milieu de chaque vignette"""
    for k in cles:
        if k in V._tex:
            t, w, h = V._tex[k]; p = t.read(); p.dimensions = w * h * 4; j = (h // 2 * w + w // 2) * 4
            VUES[k] = tuple(p[j:j + 4])


def demande(L):
    """Redemande ces vignettes jusqu'à ce qu'elles soient là"""
    def f():
        if all(k in V._tex and k not in V._comp["stale"] for k in L): return None
        V._comp["want"].update(L); V.later(); return ATTENDS
    return f


def regarde():
    VUES.clear(); h = bpy.types.SpaceView3D.draw_handler_add(milieu, (), "WINDOW", "POST_PIXEL")
    A("VIEW_3D").tag_redraw(); bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1); bpy.types.SpaceView3D.draw_handler_remove(h, "WINDOW")


def bonne(k, rgb):
    """Rouge, vert ou bleu : la composante la plus forte, et une image opaque à cet endroit"""
    v = VUES.get(k)
    return bool(v) and v[3] > 250 and max(range(3), key=lambda c: v[c]) == rgb.index(1) and v[rgb.index(1)] > 100


def change():
    peint(2, (0, 1, 0)); V._comp["stale"].add(cles[1])


def lue(n):
    """Les clés de l'aperçu de la compo ouverte : la même clé, c'est la même image, rien n'est à refaire"""
    def f(): MEM_A[n] = AC.carte(S(), bpy.context.view_layer, 1, 4, "v")
    return f


GENE = []


def suivi(nom):
    """Pendant qu'une vignette se calcule ou se dessine, l'aperçu doit croire que rien ne change. Ce que Blender signale le reste du temps ne la concerne pas"""
    vrai = getattr(V, nom)

    def f(*a, **k):
        v = AC.version(); q = vrai(*a, **k)
        GENE.extend([nom] * (AC.version() - v))
        return q
    setattr(V, nom, f)


def bouge_et_vignette():
    """Un calque bouge, et la vignette de cette compo-là se calcule avant que Blender ait rien signalé"""
    S().collection.objects[-1].location.x += .5
    V._comp["stale"].add(cles[0]); V._comp["want"].add(cles[0]); V._comp["moved"] = 0; V._tick()
    ok("la vignette de la compo ouverte s'est calculée", V._comp["ready"] == cles[0], V._comp["ready"])


MEM_A = {}
note = lambda n: lambda: MEM.__setitem__(n, memoire())
suivi("_tick"); suivi("pris")
lance([esc, cree, rien, rien, demande(cles[:2]), rien, note("deux"), lue("avant"), rien, lue("avant"), lambda: MEM_A.update(lues=len(AC._fiches)), demande(cles), rien, note("toutes"), lue("apres"), regarde,
       lambda: ok("calculer les vignettes des autres compos ne dérange pas l'aperçu de celle qui est ouverte", MEM_A["lues"] > 1 and MEM_A["avant"] and MEM_A["apres"] == MEM_A["avant"] and not GENE, (GENE, MEM_A)),
       lambda: ok("chaque compo a sa vignette", all(bonne(k, teinte(i)) for i, k in enumerate(cles, 1)), VUES),
       lambda: ok("Blender ne garde de quoi dessiner une vue que pour une vignette", len(V._comp["off"]) == 1, len(V._comp["off"])),
       lambda: ok("la mémoire ne monte pas avec le nombre de compos", MEM["toutes"] - MEM["deux"] < 100 * (N - 2), {k: round(v) for k, v in MEM.items()}),
       lue("avant"), change, demande(cles), rien, lue("apres"),
       lambda: ok("ni refaire celle d'une compo qui a changé", MEM_A["avant"] and MEM_A["apres"] == MEM_A["avant"] and not GENE, (GENE, MEM_A)), regarde, lambda: ok("une compo qui change refait la sienne, les autres restent", bonne(cles[1], (0, 1, 0)) and bonne(cles[2], teinte(3)) and bonne(cles[4], teinte(5)), VUES),
       lue("avant"), bouge_et_vignette, lue("apres"),
       lambda: ok("un calque déplacé se voit, même si la vignette de sa compo se calcule juste après", MEM_A["avant"] and not set(MEM_A["avant"].values()) & set(MEM_A["apres"].values()), MEM_A), shot("projet")])
