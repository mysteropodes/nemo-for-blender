"""Survol de la liste de la timeline : ligne, icônes, chronomètre, bords, curseurs, sortie ; et rien ne se redessine sans raison. Vraie fenêtre."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import columns, folders, liste_survol, skin, tl_colonnes as K, tl_places as P, tl_survol as V
D = "DOPESHEET_EDITOR"; X = {"n": 0}; photo = shot
def shot(n):
    def f():
        for _ in range(4): T.redraw(); bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        photo(n)()
    return f
def chan(): return G(D, "CHANNELS")
def c(): return K.cols(chan())
def scene():
    columns.poser({"masquees": []})
    with vue():
        for n, k in (("Fond", "SOLID"), ("Table", "NULL"), ("Tasse", "RECT"), ("Texte", "TEXT")): bpy.ops.nemo_kit.add_layer(kind=k); bpy.context.object.name = n
        T.attach(O("Tasse"), O("Table")); O("Fond").hide_select = True; folders.new(bpy.context, [O("Texte")], "Titres"); T.show(O("Tasse"), {"location", "scale"}); O("Tasse").keyframe_insert("location", frame=1); T.pick(bpy.context, [O("Tasse")])
def sur(x, nom="Tasse", p=None): return lambda: ev(chan().x + (x() if callable(x) else T.px(x)), ligne(nom, p)[1])
def vu(n, case, ligne_="Tasse", forme="DEFAULT"):
    def f():
        s = V.spot and V.spot[0]; o = O(ligne_) if ligne_ else None
        ok(n, s == case and (V.row is None) == (o is None) and (o is None or V.row[0] == o.session_uid) and liste_survol.AK_OT_list_hover.shape == forme, (s, V.row, liste_survol.AK_OT_list_hover.shape))
    return f
def dehors(): v = G("VIEW_3D", "WINDOW"); ev(v.x + 300, v.y + 300)
def compte():
    f = skin.liste_calque.layer
    if "f" not in X: X["f"] = f; skin.liste_calque.layer = lambda *a: (X.__setitem__("n", X["n"] + 1), f(*a))[1]
    X["n"] = 0
def bouge(): x, y = chan().x + T.px(P.NAME + 10), ligne("Tasse")[1]; [ev(x + i, y) for i in range(20)]
def titre(): r = chan(); return r.y + sum(T.marker_band(r)) / 2
def etapes(L): return [q for x, n, case, l, forme in L for q in (sur(x), rien, vu(n, case, l, forme))]
Q = [scene, rien, rien, rien] + etapes([(P.EYE, "l'œil", "EYE", "Tasse", "DEFAULT"), (P.SOLO, "le solo", "SOLO", "Tasse", "DEFAULT"), (P.LOCK, "le cadenas", "LOCK", "Tasse", "DEFAULT"), (P.TWIRL, "le triangle", "TWIRL", "Tasse", "DEFAULT"), (P.NAME + 9, "le nom : la ligne seule", None, "Tasse", "DEFAULT"),
     (lambda: c()["parent"] + T.px(8), "l'icône du parent", "PARENT", "Tasse", "DEFAULT"), (lambda: c()["parent"] + T.px(30), "la liste du parent", "PARENTS", "Tasse", "DEFAULT")]) + [
     sur(P.LOCK), rien, shot("cadenas"), sur(P.WATCH, p="scale"), rien, vu("le chronomètre", "WATCH"), shot("chronometre"), sur(P.VALUE + 4, p="scale"), rien, vu("une valeur se tire : curseur ↔", "VALUE", forme="SCROLL_X"),
     sur(P.K_KEY, p="location"), rien, vu("le losange d'une propriété animée", "K_KEY"), sur(P.K_KEY, p="scale"), rien, vu("pas de losange sans clé : rien ne s'allume", None),
     sur(lambda: c()["parent"] + T.px(30), "Fond"), rien, vu("calque verrouillé : seule sa ligne s'éclaire", None, "Fond"), sur(P.LOCK, "Fond"), rien, vu("… mais son cadenas répond", "LOCK", "Fond"),
     sur(lambda: c()["DUR"] + 5) , rien, lambda: ok("Durée se tire : curseur ↔", V.spot is None or V.spot[0] == "DUR" and liste_survol.AK_OT_list_hover.shape == "SCROLL_X", (V.spot, "DUR" in c())),
     lambda: ev(chan().x + next(x for _n, x in __import__("bl_ext.user_default.nemo_kit.col_places", fromlist=["x"]).borders(K.slots(chan()))), titre()), rien, lambda: ok("un bord de colonne : trait allumé, curseur ↔", V.edge is not None and V.row is None and liste_survol.AK_OT_list_hover.shape == "MOVE_X", (V.edge, liste_survol.AK_OT_list_hover.shape)), shot("bord"),
     lambda: ev(chan().x + c()["parent"] + T.px(40), titre()), rien, lambda: ok("un titre s'éclaire", V.spot and V.spot[0] == "TITLE", V.spot),
     sur(P.NAME + 9), *([rien] * 8), compte, rien, bouge, rien, rien, lambda: ok("bouger sur la même case ne redessine pas la liste", X["n"] <= 3 * len(T.layers(bpy.context)), X["n"]),
     dehors, rien, rien, lambda: ok("la souris sort : tout s'éteint", V.row is None and V.spot is None and V.edge is None and V.rect is None, (V.row, V.rect)), shot("dehors"),
     sur(P.NAME + 9), rien, lambda: ok("elle revient : la ligne se rallume", V.row is not None), lambda: columns.poser({"masquees": list(columns.TIMES)}), rien]
deroule(Q)
