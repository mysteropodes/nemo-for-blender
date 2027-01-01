"""L'aperçu : retoucher un calque que Blender ne suit pas (hors de sa durée) change ses clés, quel que soit le réglage ; un geste qui ne change rien ne fait pas relire les matières.
Un calque animé dans une autre compo, ou dans une compo filmée, n'empêche pas l'aperçu de se remplir."""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import apercu_cles as AC, apercu_fiche as FI, comp_layer as cl
compo(640, 360); sc.frame_start, sc.frame_end = 1, 10; vl = bpy.context.view_layer


def calque(nom):
    me = bpy.data.meshes.new(nom); me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)]); o = bpy.data.objects.new(nom, me); sc.collection.objects.link(o)
    m = bpy.data.materials.new(nom); m.use_nodes = True; me.materials.append(m); return o


vu, cache = calque("Vu"), calque("Cache")
cache.ak_entree, cache.ak_sortie, cache.ak_duree = 8, 10, True; cache.hide_viewport = True
M = cache.data.materials[0]; N = next(n for n in M.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); w = bpy.data.worlds.new("Autre"); w.use_nodes = True
g = bpy.data.node_groups.new("Groupe", "ShaderNodeTree"); g.nodes.new("ShaderNodeMath"); q = M.node_tree.nodes.new("ShaderNodeGroup"); q.node_tree = g
AC.branche(True); lues, FICHE = [], FI.fiche


def compte(x, *a, **k): lues.append(x.name); return FICHE(x, *a, **k)


FI.fiche = compte


def cles(): vl.update(); AC.ombre(); lues.clear(); return dict(AC.carte(sc, vl, 1, 10, "v"))


K = cles(); K = cles()
ok("un geste pour rien ne relit pas les matières", cles() == K and "Cache" not in {n for n in lues if n in bpy.data.materials and n not in bpy.data.objects} and "Groupe" not in lues, lues)


def essai(nom, f):
    global K
    f(); n = cles(); D = [x for x in n if n[x] != K[x]]; ok("vu : " + nom, D == [8, 9, 10], D); K = n


def courbe():
    e = N.inputs["Metallic"]
    for f, v in ((1, 0), (10, 1)): e.default_value = v; e.keyframe_insert("default_value", frame=f)


def cle():
    from bl_ext.user_default.nemo_kit.units import T
    fc = T().curves_of(M.node_tree)[0]; fc.keyframe_points[1].co.y = .5; fc.update()


def pilote():
    d = N.inputs["IOR"].driver_add("default_value").driver; d.type = "SCRIPTED"; d.expression = "1.2"


essai("la valeur d'un nœud", lambda: setattr(N.inputs["Roughness"], "default_value", .31))
essai("le réglage d'un nœud", lambda: setattr(N, "distribution", "GGX" if N.distribution != "GGX" else "MULTI_GGX"))
essai("un nœud dans un groupe", lambda: setattr(g.nodes[0], "operation", "SINE"))
essai("un lien", lambda: M.node_tree.links.new(q.outputs[0], N.inputs["Alpha"]) if len(q.outputs) else N.inputs["Alpha"].__setattr__("default_value", .5))
essai("une propriété de la matière", lambda: M.__setitem__("ak_essai", 3))
essai("un mode de fusion", lambda: setattr(M, "ak_mode", "SCREEN"))
essai("une courbe neuve", courbe)
essai("une clé déplacée", cle)
essai("un pilote", pilote)
essai("la place du calque", lambda: setattr(cache, "location", (1, 2, 0)))

# ---------------------------------------------------------------- la compo d'origine reste à son image à elle
b = calque("Anime")
for f, x in ((1, 0), (10, 5)): b.location.x = x; b.keyframe_insert("location", frame=f)
sc.frame_set(3); cles(); ok("rien n'attend", not AC.en_attente(sc))
b.location.x = 40; ok("un calque animé déplacé sans clé attend", AC.en_attente(sc)); sc.frame_set(4); sc.frame_set(3)
hote = sc.copy(); hote.name = "Hote"
for o in list(hote.collection.objects): hote.collection.objects.unlink(o)
bpy.context.window.scene = hote; vl = bpy.context.view_layer; hote.frame_set(7)
for filme in (False, True):
    with bpy.context.temp_override(scene=hote): k = cl.place(bpy.context, sc)
    from bl_ext.user_default.nemo_kit import film_marques, filmed
    filmed.turn(hote, k, filme); hote.frame_set(7); vl.update(); AC.ombre(); AC.carte(hote, vl, 1, 10, "v")
    ok(f"une compo posée n'attend rien ({'filmée' if film_marques.FILM in k else 'ses calques'})", AC._etat["plage"] is not None and not AC.en_attente(hote)); hote.frame_set(1)
FI.fiche = FICHE; AC.branche(False)
