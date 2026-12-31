"""L'effet Feu : le calcul, ce qui oblige à le refaire, ce qui se règle sans, les formes qui brûlent, la vie du calque. PARTIE : fluide, base, forme, vie, dossier"""
import os, sys, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit.fx_feu_table import START
from bl_ext.user_default.nemo_kit import fx, fx_feu_fluide as FL, fx_feu_foyer as FO, fx_feu_pose as P, fx_pile, units
C, A = bpy.context, bpy.ops.nemo_kit; T = units.T(); PART = os.environ.get("PARTIE", "")
part = lambda n: PART in ("", n)
def neuf(fin=8, w=480, h=270): compo(w, h, (.02, .02, .03)); sc.frame_end = fin
def lay(k, x=0, y=0, sx=.15, sy=.3, color=(.2, .2, .25)):
    A.add_layer(kind=k, color=color); o = C.object
    if k != "TEXT": o.scale = (sx, sy, 1)
    o.location.x += x; o.location.y += y; return o
def feu(o, calcule=True, **v):
    i = fx.add(C, o, "feu")
    for k, x in {"finesse": 0, "avance": .6, **v}.items(): o[fx_pile.prop(i, k)] = float(x)
    fx.rebuild(o); C.view_layer.update()
    if calcule: P.calcule(o, i)
    return i
def ote(o, i): fx.drop(o, i); fx.save(o, [q for q in fx.stack(o) if q[0] != i])
def image(n, f):
    rendu(n, f); m = bpy.data.images.load(sc.render.filepath, check_existing=False); m.colorspace_settings.name = "Non-Color"
    a = np.array(m.pixels[:], np.float32).reshape(m.size[1], m.size[0], 4)[::-1]; bpy.data.images.remove(m); return a[..., :3] * 255
chaud = lambda a: (a[..., 0] > 120) & (a[..., 0] > a[..., 2] * 1.6)
bleu = lambda a: int(((a[..., 2] > 120) & (a[..., 2] > a[..., 0] * 1.3)).sum())
P_ = lambda o, i, k: fx_pile.prop(i, k)
if part("fluide"):     # le fluide seul : il monte, le vent le penche, le même hasard donne le même feu, rien n'explose
    def va(vent=0, graine=1, n=60, force=1):
        a, f = FL.Air(1.6, 192, graine, 1), FO.Foyer(1.0, graine)
        for _k in range(n): f.place(.8, .8, 0, 0, 1 / 60); a.avance(1 / 60, f, {"intensite": force, "vie": 1, "turbulence": 1, "vent": vent})
        a.ferme(); return a.chaud.copy()
    a, b, d, e = va(), va(), va(vent=2), va(force=0); y, x = np.mgrid[0:a.shape[0], 0:a.shape[1]]; cx = lambda q: float((q * x).sum() / q.sum()) / a.shape[1]
    ok("le même hasard redonne le même feu", np.array_equal(a, b)); ok("le feu monte", (a[:int(a.shape[0] * .6)] > .3).sum() > 100, int((a[:int(a.shape[0] * .6)] > .3).sum()))
    ok("le vent le penche", cx(d) > cx(a) + .03, (cx(a), cx(d))); ok("sans intensité, rien ne brûle", float(e.max()) < .05, float(e.max())); ok("rien n'explose", np.isfinite(a).all() and a.max() < 20, float(a.max()))
if part("base"):
    neuf(); o = lay("RECT", y=-.9); i = feu(o, calcule=False); a = image("avant", 4); ok("avant le calcul : le calque, sans feu", not chaud(a).any() and P.a_refaire(o, i))
    P.calcule(o, i); h = o[f"ak_feu{i}"]; d = os.path.dirname(bpy.path.abspath(h["image"].filepath)); ok("une image par image de la compo", len(os.listdir(d)) == sc.frame_end - sc.frame_start + 1, (len(os.listdir(d)), sc.frame_start, sc.frame_end)); ok("à jour après le calcul", not P.a_refaire(o, i))
    a, b = image("n4", 4), image("n8", 8); ok("le feu se voit, au-dessus du calque", chaud(a).sum() > 300 and np.nonzero(chaud(a))[0].mean() < 200, int(chaud(a).sum())); ok("il bouge", np.abs(a - b).mean() > .5, float(np.abs(a - b).mean()))
    for k, v in (("eclat", 40), ("halo", 0), ("fumee", 0), ("opacite", 30), ("braises", 0)):
        q = P_(o, i, k); was = o.get(q); o[q] = float(v); o.update_tag(); C.view_layer.update(); e = image("r_" + k, 4); ok(f"{k} change l'image sans recalculer", not P.a_refaire(o, i) and np.abs(e - a).max() > 3, float(np.abs(e - a).max()))
        if was is None: del o[q]
        else: o[q] = was
    o.update_tag(); C.view_layer.update(); ok("remis, la même image", np.abs(image("n4b", 4) - a).max() < 3)
    for k, v in (("taille", 150), ("intensite", 50), ("vie", 60), ("turbulence", 0), ("vent", 90), ("x", 40), ("graine", 5), ("avance", 1), ("finesse", 1)):
        q = P_(o, i, k); was = o.get(q); o[q] = float(v); r = P.a_refaire(o, i); o[q] = was if was is not None else START[k]; ok(f"{k} demande un nouveau calcul", r and not P.a_refaire(o, i))
    q = P_(o, i, "vent"); sc.frame_set(1)
    for f, v in ((1, 0.), (8, 300.)): o[q] = v; o.keyframe_insert(f'["{q}"]', frame=f)
    ok("des clés sur le vent aussi", P.a_refaire(o, i)); P.calcule(o, i); ok("les clés comptent", np.abs(image("vent", 8) - b).mean() > .5)
if part("forme"):
    neuf(6); o = lay("TEXT", color=(.1, .8, 1)); o.data.body = "FEU"; i = feu(o); ok("un texte brûle par son contour", o[P_(o, i, "source")] == 1); a = image("texte", 5); ok("il brûle", chaud(a).sum() > 400, int(chaud(a).sum())); ok("il se lit encore", bleu(a) > 300, bleu(a))
    o[P_(o, i, "source")] = 2.0; P.calcule(o, i); b = image("surface", 5); ok("toute la surface", np.abs(a - b).mean() > 1 and chaud(b).sum() > 400, int(chaud(b).sum()))
    o[P_(o, i, "couche")] = 1.0; fx.rebuild(o); d = image("derriere", 5); ok("derrière : le texte est entier", bleu(d) > bleu(b) * 1.2, (bleu(d), bleu(b))); ok("derrière : le feu est là", chaud(d).sum() > 200, int(chaud(d).sum()))
    o[P_(o, i, "couche")] = 2.0; fx.rebuild(o); C.view_layer.update(); s0 = np.unpackbits(np.frombuffer(P.Releve(o, i).formes[0], np.uint8)).sum() if P.Releve(o, i).formes else 0; ok("caché, sa forme se lit encore", s0 > 200, int(s0)); P.calcule(o, i); d = image("seul", 5); ok("à la place : du feu, plus de texte", chaud(d).sum() > 200 and bleu(d) < 20, (int(chaud(d).sum()), bleu(d)))
if part("vie"):
    neuf(6); o = lay("RECT", y=-.5); i = feu(o); a = image("un", 5); C.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); C.view_layer.objects.active = o; A.duplicate(); q = C.object
    ok("le double brûle sans recalculer", q is not o and P.garde(q, i) is not None and not P.a_refaire(q, i), (q.name, P.garde(q, i)))
    q.location.x += 1.5; C.view_layer.update(); ok("déplacé, il demande un calcul", P.a_refaire(q, i) and not P.a_refaire(o, i)); P.calcule(q, i); b = image("deux", 5); ok("chacun son feu", chaud(b).sum() > chaud(a).sum() * 1.4, (int(chaud(a).sum()), int(chaud(b).sum())))
    ote(q, i); ok("effet enlevé : plus rien ne reste sur le calque", f"ak_feu{i}" not in q and not [m for m in q.modifiers if m.node_group and "Feu" in m.node_group.name], [m.name for m in q.modifiers]); bpy.data.objects.remove(q); ok("l'autre brûle toujours", np.abs(image("reste", 5) - a).mean() < .6, float(np.abs(image("reste", 5) - a).mean()))
    sc.frame_set(1); o.keyframe_insert("location", frame=1); o.location.x += 1.5; o.keyframe_insert("location", frame=6); P.calcule(o, i); b = image("bouge", 6); x = np.nonzero(chaud(b))[1]; ok("le feu suit le calque et traîne derrière", len(x) > 200 and x.mean() > 260, float(x.mean()) if len(x) else 0)
    j = fx.add(C, o, "hue"); ok("un effet de plus : le feu reste", P.garde(o, i) is not None and chaud(image("teinte", 5)).any()); ote(o, j)
    for sorte in ("ADJUST",):
        A.add_layer(kind=sorte); ok("refusé sur un calque d'effets", not fx_pile.fits(C.object, "feu"))
if part("dossier"):    # dans une compo posée, décalée et réduite : le feu reste sur son calque
    neuf(10); o = lay("RECT", y=-.5); i = feu(o); a = image("scene", 5); T.pick(C, [o]); print(A.comp(do="NEW", name="Dedans", attributes="MOVE")); b = image("precomp", 5); ok("précomposé : la même image", np.abs(a - b).mean() < 1, float(np.abs(a - b).mean()))
    k = C.object; k.location.x += 1; C.view_layer.update(); b = image("pose", 5); xa, xb = (np.nonzero(chaud(q))[1].mean() for q in (a, b)); ok("la compo posée bouge, le feu avec", abs(xb - xa - 100) < 6, (float(xa), float(xb)))
print("FIN")
