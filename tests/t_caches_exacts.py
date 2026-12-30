"""Un cache posé depuis la 0.8.9 : un texte animé qui sert de cache compte pour ce qu'on en voit (opacité, couleur, flou, étirement de ses lettres), et la boîte ou le trait d'un texte sont coupés net. Un cache d'avant garde son image"""
import os, sys; sys.path.insert(0, os.environ.get("R", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + "/tests"); os.environ.setdefault("AK_OUT", os.environ.get("OUT", "/tmp"))
import bpy, numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import boite_table, fx, fx_pile, masques, mattes, rendu_2d, text_prets as tp, text_range as tr
from bl_ext.user_default.nemo_kit.moteur_2d import bibliotheque
C, W, H, sorte = bpy.context, 480, 270, os.environ.get("PARTIE", "")
BT = {q[0]: q for q in boite_table.PARAMS}
def lit(p): i = bpy.data.images.load(p, check_existing=False); a = np.empty(W * H * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i); return a.reshape(H, W, 4)
def image(nom): rendu(nom, 8); return lit(sc.render.filepath)[..., :3]
def texte(P=None, effets=()):
    compo(W, H); sc.frame_set(1); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body, o.data.size, o.data.align_x = "Bonjour", 1, "CENTER"
    if P is not None:
        i = fx.add(C, o, "texte"); tp.set_use(o, i, list(P))
        for k, v in P.items(): fx.set_param(o, i, tr.SPEC[k], v)
    for k in effets: fx.add(C, o, k)
    fx.rebuild(o); C.view_layer.update(); return o
def boite(**P):
    o = texte(None, ("boite",)); i = next(q[0] for q in fx_pile.stack(o) if q[1] == "boite")
    for k, v in P.items(): fx.set_param(o, i, BT[k], float(v) if isinstance(v, int) else v)
    fx.rebuild(o); return o
def rect(x=240):
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, 0, 0)); r = C.object; C.view_layer.update()
    r.scale = (470 / (r.dimensions.x * 100 / r.scale.x), 2.6 / (r.dimensions.y / r.scale.y), 1); r.ak_x, r.ak_y = x, 135; return r
n_ecart = lambda a, b, t=.1: int((np.abs(a - b) > t).sum())
DEMI = {"t_opacite": 0, "t_debut": 50}
if sorte in ("", "texte"):          # un rectangle rouge découpé par un texte blanc a la même image que ce texte, en rouge
    for nom, P, mode, large in (("lettres effacées", DEMI, "ALPHA", 20), ("lettres à demi", {"t_opacite": 50}, "ALPHA", 20), ("lettres serrées", {"t_approche": -45, **DEMI}, "ALPHA", 20), ("lettres en 3D", {"t_ry": 50, "t_z": 40, "t_opacite": 50}, "ALPHA", 20), ("lettres floues", {"t_flou": 15}, "ALPHA", 400), ("lettres étirées", {"t_tire": 60}, "ALPHA", 400), ("lettres teintées, luminance", {"t_couleur": (1, 0, 0, 1), "t_debut": 50}, "LUMA", None)):
        o = texte(P); a = image("seul"); r = rect(); mot = mattes.give(C, r, o, mode); b = image("cache"); k = n_ecart(a[..., 0], b[..., 0])
        if large is None: g, d = b[:, :230, 0].max(), b[:, 260:, 0].max(); ok(nom, not mot and g > .9 and .05 < d < .75, (mot, round(float(g), 2), round(float(d), 2)))
        else: ok(nom, not mot and r.ak_mattes[0].exact and (a[..., 0] > .3).sum() > 1500 and k < large, (mot, k, int((a[..., 0] > .3).sum())))
    o = boite(); a = image("seul"); r = rect(); mattes.give(C, r, o); b = image("cache"); ok("un texte et sa boîte, en cache : la boîte compte", (a.max(2) > .3).sum() > 20000 and ((a.max(2) > .3) != (b[..., 0] > .3)).sum() < 150, (int((a.max(2) > .3).sum()), int(((a.max(2) > .3) != (b[..., 0] > .3)).sum())))
BOITES = (("boîte", {}), ("dégradé et contour", {"grad": 1, "forme": 1, "trait": 6}), ("ombre nette", {"oopa": 80, "ox": 20, "oy": 20, "ocouleur": (0, .3, 1, 1)}), ("percée par le texte", {"cache": 2}), ("dessinée à la main", {"main": 1, "trait": 6}), ("soulignement", None))
if sorte in ("", "boites", "boites2"):     # un grand cache ne change rien, un cache à moitié coupe au bord
    for nom, P in {"boites": BOITES[:3], "boites2": BOITES[3:]}.get(sorte, BOITES):
        o = boite(**P) if P is not None else texte(None, ("souligne",)); a = image("libre"); r = rect(); mattes.give(C, o, r); b = image("entier"); r.ak_x = 475; d = image("moitie")
        ok(nom + " : un grand cache ne change rien", (a.max(2) > .2).sum() > 1000 and n_ecart(a, b) < 20, (int((a.max(2) > .2).sum()), n_ecart(a, b))); ok(nom + " : coupée net", d[:, :238].max() < .05 and n_ecart(a[:, 243:], d[:, 243:]) < 20, (round(float(d[:, :238].max()), 2), n_ecart(a[:, 243:], d[:, 243:])))
if sorte in ("", "anciens"):        # la marque suit le cache partout, et un cache sans elle garde sa signature et son image
    o = texte(DEMI); r = rect(); mattes.give(C, r, o); neuf, a = r["ak_mats"], image("neuf"); r.ak_mattes[0].exact = False; vieux = mattes.sign(r)
    ok("sans la marque, la signature d'avant", "exact" in neuf and "exact" not in vieux, (neuf, vieux)); mattes.settle(sc); b = image("vieux"); ok("un cache d'avant montre encore toutes les lettres", (b[:, 260:, 0] > .5).sum() > 500 > (a[:, 260:, 0] > .5).sum(), (int((b[:, 260:, 0] > .5).sum()), int((a[:, 260:, 0] > .5).sum())))
    ok("rien à refaire ensuite", not mattes.settle(sc)); mattes.give(C, r, o); ok("régler un cache d'avant ne change pas sa marque", len(r.ak_mattes) == 1 and not r.ak_mattes[0].exact)
    for q in (True, False): r.ak_mattes[0].exact = q; ok(f"un masque copié garde sa marque ({q})", masques._dit(r.ak_mattes[0])["exact"] == q); k = r.copy(); sc.collection.objects.link(k); ok(f"un calque copié aussi ({q})", k.ak_mattes[0].exact == q); bpy.data.objects.remove(k)
    s = rect(100); s.name = "Autre"; C.view_layer.update(); r.ak_mattes[0].exact = False; C.view_layer.objects.active = r; [q.select_set(q == r) for q in sc.objects]
    bpy.ops.nemo_kit.track_matte(do="SWAP", i=0, name=s.name); ok("un cache remplacé par un autre est un nouveau cache", [(mattes.target(q), q.exact) for q in r.ak_mattes] == [(s, True)]); r.ak_mattes[0].exact = False; bpy.ops.nemo_kit.track_matte(do="ADD", name=o.name); ok("en ajouter un ne change pas l'ancien", [q.exact for q in r.ak_mattes] == [False, True])
    r.ak_mattes[1].exact = False; bpy.ops.nemo_kit.track_matte(do="SET", name=o.name); ok("choisir de nouveau le même cache le met à jour", [(mattes.target(q), q.exact) for q in r.ak_mattes] == [(o, True)])
if sorte in ("", "exports"):        # l'export SVG et le moteur 2D donnent la même chose que Blender
    def feuille(nom): p = os.path.join(OUT, nom + ".svg"); sc.frame_set(8); C.view_layer.update(); bpy.ops.nemo_kit.svg("EXEC_DEFAULT", True, filepath=p, suite=False, link=False); return open(p, encoding="utf-8").read()
    o = texte(DEMI); r = rect(); mattes.give(C, r, o); t = feuille("cache"); ok("SVG : un texte animé en cache est un masque", "mask=" in t and "clip-path=" not in t, len(t))
    if bibliotheque():
        for nom in ("texte en cache", "boîte coupée"):
            sc.frame_start = sc.frame_end = 8; I = []
            for m in ("AUTO", "BLENDER"): bpy.ops.nemo_kit.export("EXEC_DEFAULT", filepath=os.path.join(OUT, f"{nom[:5]}_{m}_"), kind="PNG", moteur=m); p = next(q for q in sorted(os.listdir(OUT)) if q.startswith(f"{nom[:5]}_{m}_")); a = lit(os.path.join(OUT, p)); I.append((rendu_2d.dernier.get("par"), a[..., :3] * a[..., 3:]))
            e = np.abs(I[0][1] - I[1][1]).max(2); ok("moteur 2D : " + nom, I[0][0] == "moteur 2D" and (I[1][1].max(2) > .3).sum() > 1000 and e.mean() < .004 and (e > .5).sum() < 30, (I[0][0], round(float(e.mean()), 4), int((e > .5).sum()))); o = boite(); r = rect(475); mattes.give(C, o, r)
    else: print("A PART pas de moteur 2D ici", flush=True)
    for nom, o in (("à boîte", lambda: boite()), ("souligné", lambda: texte(None, ("souligne",))), ("flou", lambda: texte({"t_flou": 15})), ("sous un effet de flou", lambda: texte(None, ("blur",)))):
        o = o(); r = rect(475); mattes.give(C, o, r); t = feuille("sous"); ok("SVG : un texte " + nom + " reste là sous un cache", "<image" in t, len(t))
print("FIN", flush=True)
