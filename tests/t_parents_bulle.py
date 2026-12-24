"""Bulle des parents : délai, contenu, place, clic, et tout ce qui la referme. Vraie fenêtre."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import bulle as B, columns, folders, multiparent as mp, parents_commandes, parents_lecture as PL, precomp, tl_colonnes as K, tl_places as P
D = "DOPESHEET_EDITOR"; X = {}; photo = shot
UI = os.environ.get("AK_UI")                          # échelle de l'interface, 1 si rien n'est dit
if UI: bpy.context.preferences.view.ui_scale = float(UI)
def shot(n):
    def f():
        for _ in range(4): T.redraw(); bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        photo(n)()
    return f
def chan(): return G(D, "CHANNELS")
def scene():
    columns.poser({"masquees": list(columns.TIMES)})
    with vue():
        for n, k in (("Fond", "SOLID"), ("Table", "NULL"), ("Main gauche", "NULL"), ("Bras", "NULL"), ("Corps", "NULL"), ("Tasse", "RECT"), ("Rond", "ELLIPSE"), ("Seul", "RECT")): bpy.ops.nemo_kit.add_layer(kind=k); bpy.context.object.name = n
        T.attach(O("Main gauche"), O("Bras")); T.attach(O("Bras"), O("Corps")); T.attach(O("Rond"), O("Table"))
        T.attach(O("Tasse"), O("Table")); parents_commandes.drop(bpy.context, O("Tasse"), O("Main gauche"), "", True, False)
        o = O("Tasse"); o["ak_inf1"], o["ak_inf2"] = 30.0, 70.0
        for f, a, b in ((1, 100, 0), (20, 0, 100)):
            o["ak_inf1"], o["ak_inf2"] = float(a), float(b); o.keyframe_insert(mp.path(1), frame=f); o.keyframe_insert(mp.path(2), frame=f)
        S().frame_set(15); T.pick(bpy.context, [O("Fond")])
def voir(nom):
    """À grande échelle peu de lignes tiennent : celle qu'on vise remonte en haut de la liste, la bulle a toute la place dessous"""
    r = chan()
    with bpy.context.temp_override(window=W(), area=A(D), region=r):
        q = next(z for z in T.rows(bpy.context, r)[0] if z[1].name == nom); low, high = T.foot(r)[1], T.marker_band(r)[0]
        if UI and abs(q[3] - high) > 2 or q[2] < low or q[3] > high: T.scroll(bpy.context, r, S().ak_defile + high - q[3]); T.redraw()
    return ligne(nom)[1]
def icone(nom): voir(nom); return chan().x + K.cols(chan())["parent"] + T.px(8), ligne(nom)[1]
def sur(nom): return lambda: ev(*icone(nom))
def ouverte(): return B.opened is not None and B.opened.rect is not None
def dans(i): b = B.opened; _p, a, z = b.spots[i]; return chan().x + b.rect[0] + T.px(40), chan().y + (a + z) / 2
def ouvre(nom): return [sur(nom), quand(ouverte, max=25), rien]
def ferme(n): return lambda: ok(n, not B.opened, B.opened)
def etat(): r = chan(); b = B.opened; y = ligne("Tasse")[1] - r.y; x0, y0, x1, y1 = b.rect; X["r"] = b.rect; h = T.px(14); ok("la bulle tient dans la liste et ne couvre pas la ligne", x0 >= 0 and x1 <= r.width and y0 >= T.foot(r)[1] and y1 <= T.marker_band(r)[0] and (y1 <= y - h + 2 or y0 >= y + h - 2), (b.rect, y, r.width))
def contenu():
    L = PL.parents(O("Tasse")); ok("deux parents, leur part à l'image 15, celui qui commande", [(q[1], q[4]) for q in L] == [("Table", False), ("Main gauche", True)] and 99 < L[0][2] + L[1][2] < 101 and 50 < L[1][2] < 100, L)
    ok("la chaîne au-dessus : Bras puis Corps", [q.name for q in PL.above(O("Tasse"))] == ["Bras", "Corps"], PL.above(O("Tasse")))
def court():
    P = [B.Line("a", "A"), B.Line("b", "B", lead=True), B.Line("c", "C"), B.Line("d", "D", up=True)]
    N = [[q.name for q in B.shorten(P, n)] for n in (1, 2, 3, 4)]; ok("peu de place : la chaîne part d'abord, celui qui commande reste", N == [["B"], ["B", "et 2 autres"], ["A", "B", "C"], ["A", "B", "C", "D"]], N)
def zeros():
    o = O("Tasse"); o["ak_inf1"] = o["ak_inf2"] = 0.0; L = PL.parents(o); ok("influences à zéro : personne ne commande, et c'est dit", [(q[1], q[4]) for q in L] == [("Table", False), ("Main gauche", False), ("Aucun parent", True)] and PL.above(o) == [], L)
    o["ak_inf1"], o["ak_inf2"] = 30.0, 70.0
def serree():
    """Beaucoup de lignes dans peu de place"""
    from types import SimpleNamespace as NS; r = NS(width=500); mal = []
    for h in range(60, 400, 7):
        t = NS(foot=lambda _r: (0, T.px(20)), marker_band=lambda _r, h=h: (T.px(h), T.px(h + 20)))
        for y in range(24, h - 28, 9):
            for n in (1, 3, 9):
                Z, b, tete = B.fits(NS(t=t, u=T.px, ctx=NS(region=r)), T.px(y), T.px(y + 28), [B.Line(None, "x")] * n); k = len(Z); z = b + T.px(B.LINE) * k + 2 * T.px(B.PAD) + tete
                if k and (b < T.px(20) or z > T.px(h) or b < T.px(y + 28) and z > T.px(y)): mal.append((h, y, n, b, k, z))
    ok("à toutes les hauteurs : dans la liste, jamais sur la ligne", not mal, mal[:2])
def lire():
    with vue(): bpy.ops.screen.animation_play()
def glisse(): x, y = icone("Tasse"); ev(x, y, "LEFTMOUSE", "PRESS"); ev(x - 40, y - 30)
Q = [scene, rien, rien, rien, contenu, sur("Tasse"), rien, lambda: vite("rien avant le délai", not B.opened), quand(ouverte, max=25), rien, lambda: ok("la bulle s'ouvre", ouverte()), etat, shot("bulle"),
     lambda: ev(*dans(1)), rien, lambda: ok("on entre dans la bulle : elle reste, le nom s'éclaire", ouverte() and B.opened.over == 1, B.opened), shot("bulle_nom"), lambda: clic(*dans(1)), rien, rien, lambda: ok("un clic sur un nom choisit ce calque", bpy.context.view_layer.objects.active == O("Main gauche") and O("Main gauche").select_get() and not O("Fond").select_get() and not B.opened, bpy.context.view_layer.objects.active), shot("choisi"),
     *ouvre("Tasse"), *([lambda: ok("en grand, la place manque : la chaîne part, les deux parents restent", [q[0] for q in B.opened.spots] == [O("Table"), O("Main gauche")], B.opened.spots)] if UI else
     [lambda: ev(*dans(2)), rien, lambda: clic(*dans(2)), rien, rien, lambda: ok("… et un nom de la chaîne aussi", bpy.context.view_layer.objects.active == O("Bras"), bpy.context.view_layer.objects.active)]),
     sur("Seul"), *[rien] * 7, ferme("un calque sans parent n'a pas de bulle"),
     *ouvre("Rond"), lambda: ok("un seul parent : la bulle le montre", ouverte() and len(B.opened.spots) == 1), shot("un_parent"), lambda: ev(chan().x + T.px(P.NAME + 8), voir("Rond")), rien, ferme("la souris quitte l'icône : elle se ferme"),
     lambda: ev(chan().x + K.cols(chan())["parent"] + T.px(40), voir("Tasse")), *[rien] * 7, ferme("le reste de la colonne Parent n'ouvre rien"),
     *ouvre("Tasse"), glisse, rien, ferme("tirer la spirale la ferme"), *[rien] * 6, ferme("… et elle ne revient pas pendant le geste"), lambda: ev(icone("Tasse")[0] - 40, icone("Tasse")[1] - 30, "ESC", "PRESS"), rien, rien,
     *ouvre("Tasse"), lambda: setattr(S(), "ak_defile", S().ak_defile + 0) or T.scroll(bpy.context, chan(), S().ak_defile), rien, lambda: ok("sans vrai défilement elle reste", ouverte()), lambda: ev(5, 5), rien, rien, ferme("la souris sort de la liste : elle se ferme"),
     *ouvre("Tasse"), lambda: clic(*icone("Tasse"), "RIGHTMOUSE"), rien, rien, ferme("un clic droit ouvre son menu, sans la bulle"), esc, rien, sur("Fond"), rien,
     *ouvre("Tasse"), lambda: (X.__setitem__("d", S().ak_defile), T.scroll(bpy.context, chan(), X["d"] - 40 if X["d"] >= 40 else X["d"] + 40), T.redraw()), rien, rien, lambda: ok("la liste a défilé : plus de bulle", S().ak_defile != X["d"] and not B.opened, (S().ak_defile, B.opened)), lambda: (T.scroll(bpy.context, chan(), 0), T.redraw()), rien,
     *ouvre("Tasse"), lambda: ev(*dans(0)), rien, lambda: clic(chan().x + T.px(P.NAME + 8), voir("Corps")), rien, rien, lambda: ok("un clic ailleurs fait son travail et la ferme", not B.opened and O("Corps").select_get(), bpy.context.view_layer.objects.active),
     lambda: (O("Table").__setattr__("hide_select", True), T.redraw()), *ouvre("Tasse"), lambda: clic(*dans(0)), rien, rien, lambda: ok("un parent verrouillé ne se choisit pas", not O("Table").select_get() and O("Corps").select_get()), lambda: setattr(O("Table"), "hide_select", False),
     *ouvre("Tasse"), lire, rien, rien, ferme("la lecture la ferme"), sur("Rond"), *[rien] * 7, lambda: ok("on lit bien la compo", W().screen.is_animation_playing), ferme("pas de bulle pendant la lecture"), lire, rien,
     lambda: bpy.data.objects.remove(O("Seul")), *ouvre("Rond"), lambda: bpy.data.objects.remove(O("Rond")), lambda: T.redraw(), rien, rien, ferme("le calque disparaît : la bulle aussi"), zeros, court, serree]
deroule(Q)
