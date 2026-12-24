"""Sans fenêtre : « D'un bloc ». L'opacité, le flou et les modes d'une compo posée passent sur son image entière, comme une précomposition d'After."""
import os, sys; os.environ["AK_Q"] = "rien"
src = open(os.path.join(os.environ["AK_TESTS"], "t_comps.py")).read().rsplit("for f in (", 1)[0]; exec(compile(src, "t", "exec"), globals())
from bl_ext.user_default.nemo_kit import fx_pile
from bl_ext.user_default.nemo_kit import fusion, fusion_ordre
lin_ = lambda a: np.where(a / 255 <= .04045, a / 255 / 12.92, ((a / 255 + .055) / 1.055) ** 2.4)
def voit(im, q): im = im.reshape(270, 480, -1); return [round(float(v), 3) for v in lin_(im[270 - 1 - q[1], q[0], :3].astype(float))]
def duo(nom="Duo"):
    """Un rouge plein recouvre un vert plein : à moitié opaque, le vert ne doit pas se voir au travers"""
    s = neuve(nom); lay("RECT", "Dessous", (0, 1, 0), 0, 0, .5); lay("RECT", "Dessus", (1, 0, 0), 0, 0, .3); tri(); return s
def pres(a, b, e=.02): return all(abs(x - y) < e for x, y in zip(a, b))
M = (240, 135)
def opacite():
    A = vide(); B = duo(); va(A); lay("SOLID", "Fond", (0, 0, 1), s=1); k = cl.place(C, B); T.ensure_opacity(k); tri(); r0 = px("bl0", 10); ok("à 100 %, rien à composer", not fusion.wanted(A) and not fusion_ordre.blocks(A)); ok("posée : d'un bloc d'office", k.ak_entier)
    k["ak_opacite"] = 50.0; k.update_tag(); a = voit(px("bl50", 10), M); ok("à 50 %, le dessous ne se voit pas", pres(a, (.5, 0, .5)), a)
    k.ak_entier = False; tri(); b = voit(px("bl50n", 10), M); ok("décoché : calque par calque, comme la 0.8", pres(b, (.5, .25, .25)), b); k.ak_entier = True; tri(); a = voit(px("bl50b", 10), M); ok("recoché", pres(a, (.5, 0, .5)), a)
    lin(k, '["ak_opacite"]' if False else "location", (1, 0), (50, 0), i=0); k["ak_opacite"] = 0.0; k.keyframe_insert('["ak_opacite"]', frame=1); k["ak_opacite"] = 100.0; k.keyframe_insert('["ak_opacite"]', frame=21)
    for fc in T.curves_of(k):
        for q in fc.keyframe_points: q.interpolation = "LINEAR"
    r = {f: voit(px(f"bla{f}", f), M) for f in (1, 11, 21, 30)}; ok("opacité animée", pres(r[1], (0, 0, 1)) and pres(r[11], (.5, 0, .5)) and pres(r[21], (1, 0, 0)) and pres(r[30], (1, 0, 0)), r); ok("tout opaque : même image qu'avant", ecart(px("bla30b", 30), r0)[1] == 0, ecart(px("bla30c", 30), r0)); ok("rien ne reste après le rendu", not [s for s in D.scenes if s.name.startswith(fusion.TEMP)])
def etages():
    A = vide(); B = duo(); E = neuve("Etage"); p = cl.place(C, B); T.ensure_opacity(p); tri(); va(A); lay("SOLID", "Fond", (0, 0, 1), s=1); k = cl.place(C, E); T.ensure_opacity(k); tri(); q = next(x for x in cl.every(cl.scan(A, k)) if cl.comp_of(x)); ok("le bloc du dedans suit", q.ak_entier)
    k["ak_opacite"] = 50.0; k.update_tag(); p["ak_opacite"] = 50.0; p.update_tag(); cl.settle(A); a = voit(px("et", 10), M); ok("50 % dans 50 %", pres(a, (.25, 0, .75)), a)
    k.ak_entier = False; tri(); a = voit(px("et2", 10), M); print("INFO", [(type(q), q) for q in fusion.program(A, fusion.drawn(A, lambda o: True))]); ok("un étage d'un bloc, l'autre non", pres(a, (.25, 0, .75)), a)
def modes():
    A = vide(); B = duo(); [o for o in B.objects if o.name == "Dessus"][0].active_material.ak_mode = "MULTIPLY"; va(A); lay("SOLID", "Fond", (1, 0, 1), s=1); k = cl.place(C, B); tri(); a = voit(px("mo", 10), M); ok("un mode du dedans reste dans la compo", pres(a, (0, 0, 0)), a)
    k.ak_entier = False; tri(); b = voit(px("mo2", 10), M); print("INFO sans bloc", b)
def ombre():
    A = vide(); B = duo(); va(A); lay("SOLID", "Fond", (1, 1, 1), s=1); k = cl.place(C, B); T.ensure_opacity(k); i = fx.add(C, k, "shadow"); k.update_tag(); tri(); p0 = px("om0", 10); k["ak_opacite"] = 50.0; k.update_tag(); p1 = px("om1", 10); w = lin_(p0.reshape(270, 480, -1)[..., :3].astype(float)) * .5 + .5; E = np.abs(lin_(p1.reshape(270, 480, -1)[..., :3].astype(float)) - w).max(2)[2:-2, 2:-2]; e = E.max(); print("INFO ombre", np.argwhere(E > .02)[:6].tolist(), int((E > .02).sum()), int((p0.reshape(270, 480, -1)[..., :3].min(2) < 250).sum())); ok("ombre comprise dans l'opacité", e < .03, round(float(e), 4))
def flou():
    A = vide(); B = duo(); va(A); lay("SOLID", "Fond", (0, 0, 1), s=1); k = cl.place(C, B); T.ensure_opacity(k); tri(); p0 = px("fl0", 10); i = fx.add(C, k, "blur"); k.update_tag(); tri(); p = px("fl1", 10); ok("flou sur l'image entière", ecart(p, p0)[1] > 300 and pres(voit(p, M), (1, 0, 0)) and all(('"blur"' in o.get("ak_fxs", "")) == (not fusion.LIVE) for o in membres(k).values()), voit(p, M))
    ok("mosaïque proposée à un bloc, à partir de Blender 5.3", fx_pile.fits(k, "mosaic") == fusion.LIVE); k.ak_entier = False; tri(); ok("et pas à un dossier ordinaire", not fx_pile.fits(k, "mosaic")); p2 = px("fl2", 10); ok("décoché : chaque calque flouté", ecart(p2, p0)[1] > 300); k.ak_entier = True; tri(); ok("recoché : pareil", ecart(px("fl3", 10), p)[1] == 0)
def dossier():
    A = vide(); lay("SOLID", "Fond", (0, 0, 1), s=1); a, b = lay("RECT", "v", (0, 1, 0), s=.5), lay("RECT", "r", (1, 0, 0), s=.3); c = folders.new(C, [a, b], "Boite"); tri(); k = precomp.ctl(c); T.ensure_opacity(k); ok("un dossier ne change pas d'office", not k.ak_entier); k["ak_opacite"] = 50.0; k.update_tag(); x = voit(px("do1", 10), M); k.ak_entier = True; tri(); y = voit(px("do2", 10), M); ok("dossier d'un bloc, si on le coche", pres(x, (.5, .25, .25)) and pres(y, (.5, 0, .5)), (x, y))
def tardif():
    """Masqué au moment où la pile se range, un calque qui commence plus tard a quand même la bonne hauteur"""
    A = vide(); B = duo(); va(A); lay("SOLID", "Fond", (0, 0, 1), s=1); lay("RECT", "Témoin", (1, 1, 1), -1.6, .7, .1); tri(); A.frame_set(1); k = cl.place(C, B, frame=6); T.ensure_opacity(k); k["ak_opacite"] = 50.0; k.update_tag(); cl.settle(A); objs = fusion.drawn(A, lambda o: True)
    P = fusion.program(A, objs); z = sorted(fusion.world(o).translation.z for o in objs if o.type != "EMPTY"); ok("hauteurs toutes différentes", min(b - a for a, b in zip(z, z[1:])) > .004, [round(v, 3) for v in z]); q = px("ta", 10); r = q.reshape(270, 480, -1); ok("le fond et le témoin gardent leur couleur", pres(voit(q, (5, 135)), (0, 0, 1)) and lin_(r[..., :3].astype(float)).min(2).max() > .98 and pres(voit(q, M), (.5, 0, .5)), (voit(q, (5, 135)), voit(q, M), P))
for f in (opacite, tardif, etages, modes, ombre, flou, dossier): essai(f)
