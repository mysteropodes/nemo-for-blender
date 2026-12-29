"""Le trait entre deux clés, à la souris : violet au repos, bleu une fois choisi, orange pendant qu'on le tire, bleu au relâchement ou après Échap"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import gestes_dessin, trait_cles
N = "Rectangle"; att = (rien,) * 4
def cree():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
    o = O(N)
    for f, x in ((10, 200), (40, 900), (70, 1500)): S().frame_set(f); o.ak_x = x; o.keyframe_insert("location", frame=f)
    T.show(o, {"location"}); T.drop_keys(bpy.context); S().frame_set(0); T.redraw()
def ou(f):
    """Le point de l'écran à l'image f, sur la ligne de la position"""
    r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + T.x_of(r, f, T.late(O(N), "location")), ligne(N, "location")[1]
F = lambda: sorted({round(k.co.x) for k in T.curves_for(O(N), "location")[0].keyframe_points})
PRIS = lambda: trait_cles.choisis(T.key_shapes(O(N), "location"))
def teinte(f):
    """La couleur du trait à l'image f, lue sur une capture"""
    q = OUT + "/_trait.png"
    with bpy.context.temp_override(window=W()): photo(q)
    i = bpy.data.images.load(q); w, h = i.size; x, y = ou(f); k = w / W().width
    n = (int(y * k) * w + int(x * k)) * 4; c = i.pixels[n:n + 3]; bpy.data.images.remove(i)
    r, v, b = c
    return ("orange" if r > b + .2 else "bleu" if b > .8 and v > .5 else "violet" if b > r > v else "rien"), [round(z, 2) for z in c]
def voit(n, f, veut):
    def lit(): t = teinte(f); ok(n, t[0] == veut, t)
    return lit
def main(f, v, t="LEFTMOUSE"): return lambda: ev(*ou(f), t, v)
def va(f): return lambda: ev(*ou(f))
pas = [cree, *att, voit("au repos : violet", 25, "violet"), shot("tc_repos"),
 va(25), main(25, "PRESS"), main(25, "RELEASE"), *att, lambda: ev(ou(25)[0], ou(25)[1] + 200), *att,
 lambda: ok("un clic sur le trait prend ses deux clés", PRIS() == [(10, 40)], PRIS()), voit("choisi : bleu", 25, "bleu"), voit("l'autre morceau reste violet", 55, "violet"), shot("tc_choisi"),
 va(25), main(25, "PRESS"), va(28), va(33), *att, lambda: ok("les clés suivent la souris", F() == [18, 48, 70] and gestes_dessin.tire, F()), voit("tiré : orange", 25, "orange"), voit("l'autre morceau ne change pas", 60, "violet"), shot("tc_tire"),
 main(33, "RELEASE"), *att, voit("relâché : bleu", 25, "bleu"), lambda: ok("plus rien n'est tiré", not gestes_dessin.tire),
 va(30), main(30, "PRESS"), va(34), va(38), *att, voit("tiré encore : orange", 32, "orange"), lambda: touche("ESC", "DOPESHEET_EDITOR"), *att,
 lambda: ok("Échap : tout revient", F() == [18, 48, 70] and not gestes_dessin.tire, F()), voit("après Échap : bleu", 25, "bleu"), main(38, "RELEASE"), *att]
def toutes():
    for fc in T.curves_of(O(N)):
        for k in fc.keyframe_points: k.select_control_point = True
    T.redraw()
pas += [toutes, *att, lambda: ok("trois clés choisies : un seul trait", PRIS() == [(18, 70)], PRIS()), voit("et il est bleu partout", 60, "bleu"),
 lambda: T.drop_keys(bpy.context), T.redraw, *att, voit("plus rien de choisi : violet", 25, "violet")]
deroule(pas, .15)
