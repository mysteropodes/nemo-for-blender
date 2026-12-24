"""Bulles des caches : le badge d'un calque qui sert de cache, et l'icône Cache d'un calque qui en a plusieurs. Vraie fenêtre."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import bulle as B, caches_lecture as CL, columns, folders, liste_survol, tl_colonnes as K, tl_survol as V
D = "DOPESHEET_EDITOR"; X = {}; photo = shot
UI = os.environ.get("AK_UI")
if UI: bpy.context.preferences.view.ui_scale = float(UI)
def shot(n):
    def f():
        for _ in range(4): T.redraw(); bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        photo(n)()
    return f
def chan(): return G(D, "CHANNELS")
def cache(do, layer, name, folder=False, i=0): bpy.ops.nemo_kit.track_matte(do=do, layer=layer, name=name, folder=folder, i=i)
def scene():
    columns.poser({"masquees": list(columns.TIMES)})
    with vue():
        for n, k in (("Fond", "SOLID"), ("Range", "RECT"), ("Photo", "RECT"), ("Titre", "RECT"), ("Rond", "ELLIPSE"), ("Forme", "ELLIPSE"), ("Seul", "RECT")): bpy.ops.nemo_kit.add_layer(kind=k); bpy.context.object.name = n
        cache("SET", "Photo", "Forme"); cache("SET", "Titre", "Forme"); cache("MODE", "Titre", ""); cache("INVERT", "Titre", ""); cache("ADD", "Titre", "Rond"); cache("SET", "Range", "Forme"); cache("SET", "Fond", "Range")
        X["c"] = folders.new(bpy.context, [O("Range")], "Tiroir"); X["c"].ak_ouvert = False; T.pick(bpy.context, [O("Seul")])
def rangee(nom):
    """(bas, haut) d'une ligne, calque ou dossier"""
    r = chan()
    with bpy.context.temp_override(window=W(), area=A(D), region=r): rows, subs, *_ = T.rows(bpy.context, r)
    return next(((a, b) for _i, o, a, b in rows if o.name == nom), None) or next(((a, b) for c, p, a, b, _d in subs if p == T.ROW_FOLDER and c.name == nom), None)
def voir(nom):
    r = chan(); q = rangee(nom); low, high = T.foot(r)[1], T.marker_band(r)[0]
    if UI and abs(q[1] - high) > 2 or q[0] < low or q[1] > high:
        with bpy.context.temp_override(window=W(), area=A(D), region=r): T.scroll(bpy.context, r, S().ak_defile + high - q[1]); T.redraw()
        q = rangee(nom)
    return r.y + sum(q) / 2
def badge(nom, dx=9): y = voir(nom); return chan().x + K.cols(chan())["name"] - T.px(dx), y
def spirale(nom): y = voir(nom); return chan().x + K.cols(chan())["matte"] + T.px(8), y
def ouverte(): return B.opened is not None and B.opened.rect is not None
def dans(i): b = B.opened; _p, a, z = b.spots[i]; return chan().x + b.rect[0] + T.px(40), chan().y + (a + z) / 2
def sur(f, nom): return lambda: ev(*f(nom))
def ouvre(f, nom): return [sur(f, nom), quand(ouverte, max=25), rien]
def ferme(n): return lambda: ok(n, not B.opened, B.opened)
def lit(nom, x=None): b = B.opened; r = chan(); t, L = B._read(bpy.context, b.key, B._find(bpy.context, r, b.key[0])) if b else ("", []); return t, [(q.name, q.right, q.more) for q in L]
def dit(n, titre, L): return lambda: ok(n, lit(n) == (titre, L) and len(B.opened.spots) == len(L), lit(n))
def place():
    r = chan(); y0, y1 = rangee("Forme"); a, b, c, d = B.opened.rect; ok("elle tient dans la liste et ne couvre pas la ligne", a >= 0 and c <= r.width and b >= T.foot(r)[1] and d <= T.marker_band(r)[0] and (d <= y0 or b >= y1), (B.opened.rect, y0, y1))
def montre(nom): r = chan(); q = rangee(nom); return q and T.foot(r)[1] <= q[0] and q[1] <= T.marker_band(r)[0]
def choisi(n, nom): return lambda: ok(n, bpy.context.view_layer.objects.active == O(nom) and O(nom).select_get() and montre(nom) and not B.opened, (bpy.context.view_layer.objects.active, rangee(nom)))
DEUX = [("Titre", "Luminance", "inversé"), ("Photo", "Alpha", "")]
Q = [scene, rien, rien, rien,
     lambda: ok("les lectures : qui se sert de Forme", [CL.title(o) for o, _q in CL.users(bpy.context, O("Forme"))] == ["Titre", "Photo", "Range"], CL.users(bpy.context, O("Forme"))),
     sur(badge, "Forme"), rien, lambda: (ok("le badge s'éclaire", V.spot and V.spot[0] == "MASK", V.spot), vite("la bulle attend", not B.opened)), shot("badge"), quand(ouverte, max=25), rien,
     dit("plusieurs usages : nom, alpha ou luminance, inversé", "Sert de cache à", DEUX + [("Range", "Alpha", "")]), place, shot("bulle"),
     lambda: ev(*dans(1)), rien, lambda: ok("on entre dans la bulle, le nom s'éclaire", ouverte() and B.opened.over == 1), lambda: clic(*dans(1)), rien, rien, choisi("un clic choisit ce calque", "Photo"),
     *ouvre(badge, "Forme"), lambda: ok("le calque du dossier fermé n'est pas dans la liste", rangee("Range") is None and not X["c"].ak_ouvert), lambda: clic(*dans(2)), rien, rien, choisi("… et celui d'un dossier fermé : le dossier s'ouvre, sa ligne se voit", "Range"), shot("dossier_ouvert"),
     *ouvre(badge, "Range"), dit("un seul usage", "Sert de cache à", [("Fond", "Alpha", "")]), lambda: ev(5, 5), rien, rien, ferme("la souris sort : elle se ferme"),
     sur(badge, "Seul"), *[rien] * 7, lambda: ok("un calque qui ne sert à personne : ni case, ni bulle", not B.opened and V.row and not (V.spot and V.spot[0] == "MASK"), V.spot),
     *ouvre(lambda n: badge(n, 17), "Forme"), lambda: ok("la case est large : le bord gauche du badge répond", ouverte()), lambda: ev(5, 5), rien,
     lambda: (setattr(O("Forme"), "ak_visible", False), T.redraw()), *ouvre(badge, "Forme"), lambda: ok("un cache dont l'œil est éteint montre aussi sa bulle", ouverte() and len(B.opened.spots) == 3), lambda: ev(5, 5), rien,
     lambda: (setattr(O("Forme"), "hide_select", True), T.redraw()), *ouvre(badge, "Forme"), lambda: ok("… et verrouillé aussi", ouverte()), lambda: ev(5, 5), rien, lambda: setattr(O("Forme"), "hide_select", False),
     *ouvre(spirale, "Titre"), dit("l'icône Cache d'un calque qui en a deux", "Caches", [("Forme", "Luminance", "inversé"), ("Rond", "Alpha", "croisé")]), shot("ses_caches"), lambda: clic(*dans(0)), rien, rien, choisi("un clic choisit un cache éteint", "Forme"),
     sur(spirale, "Photo"), *[rien] * 7, ferme("un seul cache : la colonne le dit déjà, pas de bulle"),
     lambda: cache("SWAP", "Photo", X["c"].name, True), rien, rien, lambda: ev(*badge(X["c"].name)), quand(ouverte, max=25), rien, dit("un dossier qui sert de cache a sa bulle", "Sert de cache à", [("Photo", "Alpha", "")]), shot("dossier_cache"), lambda: ev(5, 5), rien,
     *ouvre(badge, "Forme"), lambda: (columns.show(columns.hidden | {"MODE"})), rien, rien, ferme("les colonnes changent : elle se ferme"), usine := lambda: columns.poser({"masquees": list(columns.TIMES)}), rien,
     *ouvre(badge, "Forme"), lambda: [O("Titre").ak_mattes.clear(), O("Range").ak_mattes.clear(), T.redraw()], rien, rien, lambda: ok("plus aucun usage : la bulle s'en va", not B.opened, lit("")), usine]
deroule(Q)
