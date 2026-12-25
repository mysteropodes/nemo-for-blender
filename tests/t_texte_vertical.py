"""Texte vertical : une lettre par cran, une colonne par ligne, alignement, écarts animés, sens, styles de lettres, animateur, boîte, tracé qui prend le dessus, éclatement, retour à l'horizontale, projet relu sans rien perdre"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import cadres, fx, fx_pile, text_path, text_prets, text_range, text_suivi, text_vertical as tv, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
def essai(f):
    try: compo(480, 270); f()
    except Exception: ok(f.__name__, False, "exception"); traceback.print_exc()
def texte(s, cote="LEFT", taille=.4):
    A.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body, o.data.size, o.data.align_x = s, taille, cote; return o
def lettres(o):
    """[(milieu x, bas, haut)] de chaque lettre, dans la compo"""
    C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); n = len(me.vertices); co = np.zeros(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); q = me.attributes["ak_l0"]; w = np.zeros(len(q.data)); q.data.foreach_get("value", w); out = []
    for i in sorted(set(w.astype(int))):
        k = w == i; lo, hi = co[k].min(0), co[k].max(0); a, b = (o.matrix_world @ Vector(v) for v in (lo, hi)); out.append(((a.x + b.x) / 2, a.y, b.y))
    e.to_mesh_clear(); return out
def debout(o): C.view_layer.objects.active = o; T.pick(C, [o]); assert A.text_vertical() == {"FINISHED"}; return tv.mine(o)[0]
R = lambda L: [tuple(round(v, 2) for v in q) for q in L]
regle = lambda o, i, k, v: fx.set_param(o, i, tv.SPEC[k], float(v))
def colonne():
    o = texte("HILE"); j = fx.add(C, o, "texte"); fx.rebuild(o); b0 = lettres(o)[0][1]; fx.drop(o, j); fx.save(o, []); fx.rebuild(o); i = debout(o); L = lettres(o)
    ok("quatre lettres, le milieu de chacune sur l'axe", len(L) == 4 and all(abs(q[0]) < .02 for q in L), R(L)); ok("un cran de la taille du texte", all(abs(a[1] - b[1] - .4) < 1e-3 for a, b in zip(L, L[1:])), R(L)); ok("la première garde sa ligne de base", abs(L[0][1] - b0) < 1e-3, (L[0], b0))
    regle(o, i, "v_ecart", 150); M = lettres(o); ok("écart des lettres à 150 %", all(abs(a[1] - b[1] - .6) < 1e-3 for a, b in zip(M, M[1:])), R(M)); regle(o, i, "v_ecart", 100)
    for cote, part in (("CENTER", .5), ("RIGHT", 1)): o.data.align_x = cote; text_range.follow(o); M = lettres(o); ok(f"aligné {cote} : {part} de la colonne au-dessus", abs(M[0][1] - b0 - 1.2 * part) < 1e-3 and all(abs(q[0]) < .02 for q in M), R(M))
    o.data.align_x = "LEFT"; o.data.size = .8; text_range.follow(o); M = lettres(o); ok("le texte grandit : les crans aussi", abs(M[0][1] - M[1][1] - .8) < 1e-3, R(M)); o.data.size = .4; o.data.body = "HI LE"; text_range.follow(o); M = lettres(o); ok("une espace descend d'un cran", abs(M[1][1] - M[2][1] - .8) < 1e-3, R(M))
    B = cadres.box(o); ok("le cadre suit la colonne", max(v.y for v in B) - min(v.y for v in B) > 1.8 and max(v.x for v in B) - min(v.x for v in B) < .5, [tuple(round(c, 2) for c in v) for v in B][:3])
def lignes():
    o = texte("HIL\nEHI"); i = debout(o); L = lettres(o); ok("la seconde ligne part à gauche", all(abs(q[0] + .52) < .02 for q in L[3:]) and all(abs(q[0]) < .02 for q in L[:3]), R(L)); ok("les colonnes commencent à la même hauteur", abs(L[0][1] - L[3][1]) < 1e-3, R(L))
    o.data.body = "HIL"; o.data.align_y = "CENTER"; text_range.follow(o); a = lettres(o); o.data.body = "HIL\nEHI\nI "; text_range.follow(o); M = lettres(o); ok("ajouter des lignes ne bouge pas la première colonne", R(M[:3]) == R(a), (R(a), R(M))); o.data.align_x = "CENTER"; text_range.follow(o); M = lettres(o); ok("chaque colonne centrée sur elle-même, sans compter l'espace du bout ni le retour", abs(M[1][1] - a[0][1]) < 1e-3 and abs(M[4][1] - a[0][1]) < 1e-3 and abs(M[6][1] - a[0][1]) < 1e-3, R(M)); o.data.align_x = "LEFT"; o.data.body = "HIL\nEHI"; text_range.follow(o)
    regle(o, i, "v_sens", 1); regle(o, i, "v_colonne", 200); L = lettres(o); ok("de gauche à droite, à 200 %", all(abs(q[0] - .8) < .02 for q in L[3:]), R(L))
def anime():
    o = texte("HILE"); i = debout(o); p = fx_pile.prop(i, "v_ecart"); S = C.scene
    for f, v in ((0, 100.0), (10, 200.0)): o[p] = v; o.keyframe_insert(f'["{p}"]', frame=f)
    S.frame_set(0); a = lettres(o); S.frame_set(10); b = lettres(o); ok("l'écart s'anime", abs(a[0][1] - a[1][1] - .4) < 1e-3 and abs(b[0][1] - b[1][1] - .8) < 1e-3, (R(a), R(b)))
    S.frame_set(0); j = fx.add(C, o, "texte"); text_prets.set_use(o, j, ["t_y"]); fx.set_param(o, j, text_range.SPEC["t_y"], 50.0); fx.rebuild(o); c = lettres(o); ok("un animateur part de la place en colonne", all(abs(q[0] - r[0]) < .02 and abs(abs(q[1] - r[1]) - .5) < .02 for q, r in zip(c, a)), (R(a), R(c)))
def tache(m):
    """(largeur, hauteur, colonnes séparées) des points allumés"""
    c, l = np.flatnonzero(m.any(0)), np.flatnonzero(m.any(1)); return (0, 0, 0) if not len(c) else (int(c[-1] - c[0] + 1), int(l[-1] - l[0] + 1), 1 + int((np.diff(c) > 1).sum()))
def vue(nom):
    rendu(nom, C.scene.frame_current); i = bpy.data.images.load(os.path.join(OUT, nom + ".png"), check_existing=False); i.colorspace_settings.name = "Non-Color"; w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i); return a.reshape(h, w, 4)[::-1, :, :3]
jaune = lambda a: (a[..., 0] > .6) & (a[..., 2] < .35)
def boite():
    from bl_ext.user_default.nemo_kit import boite_table as t
    o = texte("HILE\nHIL", "CENTER", .5); o.data.align_y = "CENTER"; debout(o); i = fx.add(C, o, "boite"); V = {**t.START, "mx": 8, "my": 8, "couleur": (1, .8, 0, 1)}
    for q in t.PARAMS:
        if q[0] in V: x = V[q[0]]; o[fx.prop(i, q[0])] = x if q[2] == t.S else tuple(x) if q[2] == t.C else float(x)
    fx.rebuild(o); vues = {}
    for par, nom in ((0, "texte"), (1, "ligne"), (3, "lettre")): o[fx_pile.prop(i, "par")] = par; fx.rebuild(o); C.view_layer.update(); a = vue(f"vertical_{nom}"); vues[nom] = tache(jaune(a)); blanc = tache(a.min(2) > .8)
    ok("une boîte autour de tout", vues["texte"][2] == 1 and vues["texte"][1] > blanc[1] + 12 and vues["texte"][0] > blanc[0] + 12, (vues, blanc)); ok("une boîte par colonne", vues["ligne"][2] == 2 and vues["ligne"][1] > blanc[1] + 12, vues); ok("une boîte par lettre", vues["lettre"][2] == 2, vues)
def trace():
    o = texte("HILE"); debout(o); a = lettres(o); A.add_layer(kind="ELLIPSE", color=(1, 0, 0)); x = C.object; text_suivi.attach(C, o, x); fx.rebuild(o); ok("sur un tracé, la colonne attend", tv.NAME not in o.modifiers and text_path.spec(o) is not None, [m.name for m in o.modifiers]); text_suivi.attach(C, o, None); fx.rebuild(o); ok("le tracé retiré, elle revient", R(lettres(o)) == R(a), R(lettres(o)))
def cadre():
    from bl_ext.user_default.nemo_kit import cadres, cage
    o = texte("HIL\nEHI"); ok("à l'horizontale, le cadre de Blender", not cage.special(o)); debout(o); C.view_layer.update(); B = cadres.box(o); L = lettres(o); x, y = [q.x for q in B], [q.y for q in B]
    ok("le cadre suit les colonnes", cage.special(o) and max(y) - min(y) > max(x) - min(x) > .4 and all(min(x) - .01 < q[0] < max(x) + .01 for q in L), (min(x), max(x), min(y), max(y), R(L)))
def retour():
    o = texte("HILE"); n = len(o.modifiers); debout(o); T.pick(C, [o]); A.text_vertical(); ok("un second clic remet à l'horizontale", tv.mine(o) is None and tv.NAME not in o.modifiers and len(o.modifiers) == n, [m.name for m in o.modifiers])
    A.add_layer(kind="RECT", color=(1, 0, 0)); ok("pas sur une forme", not A.text_vertical.poll() and not fx_pile.fits(C.object, "vertical"))
def relu():
    o = texte("HIL\nEHI", "CENTER"); debout(o); a, n = R(lettres(o)), o.name; p = os.path.join(OUT, "vertical.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); o = bpy.data.objects[n]; ok("projet relu : même place", R(lettres(o)) == a, R(lettres(o)))
for f in (colonne, lignes, anime, boite, trace, cadre, retour, relu): essai(f)
