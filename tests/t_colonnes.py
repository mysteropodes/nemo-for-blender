"""Colonnes de la timeline : menu, F4, places, et Entrée, Sortie, Durée, Étirement qu'on tire ou qu'on tape. Vraie fenêtre."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import col_places, tl_places
from bl_ext.user_default.nemo_kit import columns, folders, dossiers_lus, scripts
C = bpy.context; N = bpy.ops.nemo_kit; X = {}
def chan(): return G("DOPESHEET_EDITOR", "CHANNELS")
def cc(): return skin.cols(chan())
def pose(*masque):
    def f(): columns.show(masque)
    return f
def scene():
    columns.show(columns.TIMES)
    with vue():
        for k in ("NULL", "RECT", "ELLIPSE", "TEXT"): N.add_layer(kind=k)
    c = folders.new(bpy.context, [O("Ellipse")], "Lot"); c.ak_ouvert = True
    o = O("Rectangle"); T.pick(bpy.context, [o]); W().view_layer.objects.active = o
    T.give_span(o, S()); T.set_span(o, 20, 69)
    for f, x in ((20, 0), (45, 3), (69, 0)): o.location.x = x; o.keyframe_insert("location", frame=f)
    T.show(o, {"location"})
class Faux:
    def __init__(s, w): s.width = w; s.height = 300
def ancien(w):
    """Les places d'avant ce menu, recopiées pour comparer. Une seule a changé depuis, en 0.8.4 : trop étroite pour le nom et Parent, la liste ne garde que le nom ; Parent le couvrait"""
    u = T.px; tight = u(510) <= w < u(640); parent = w - u(84 if tight else 104)
    if w - u(104) < u(tl_places.NAME + 60): return {"name": w, "parent": col_places.GONE, "pw": 0}
    if w < u(400): return {"name": parent, "parent": parent}
    out, left = {"parent": parent}, parent
    if w >= u(510): out["mw"] = u(110 if tight else 132); left = out["matte"] = left - out["mw"]
    out["mode"] = left = left - u(64 if tight else 82)
    out.update(modew=u(58 if tight else 76), name=left - u(62), fx=left - u(51), blur=left - u(32), cube=left - u(13))
    return out
def places():
    def pareil(w): c, a = skin.cols(Faux(w)), ancien(w); a["name"] -= T.px(columns.SHY) if "shy" in c else 0; return all(c.get(k) == v for k, v in a.items()) and not set(c) - set(a) - {"end", "cache", "shy", "slots", "pw", "tw", "whip", "cross"}        # le fantôme ne prend de place qu'au nom
    bad = [w for w in range(60, 1400, 7) if not pareil(w)]
    ok("colonnes d'origine : mêmes places qu'avant, à toutes les largeurs", not bad, bad[:5])
    import itertools
    faux = []
    for r in range(len(columns.COLS) + 1):
        for m in itertools.combinations([k for k, _n in columns.COLS], r):
            columns.hidden.clear(); columns.hidden.update(m); columns.place()
            for w in (260, 380, 450, 542, 640, 800, 1100):
                c, u = skin.cols(Faux(w)), T.px
                L = [("name", c["name"])] + ([("shy", c["shy"] - u(9))] if "shy" in c else []) + ([("fx", c["fx"] - u(11))] if "fx" in c else []) + [(k, c[k]) for k in ("mode", "matte") if k in c] + ([("parent", c["parent"])] if c["pw"] else []) + [(k, c[k]) for k in columns.TIMES if k in c] + [("bord", w)]
                if [q[1] for q in L] != sorted(q[1] for q in L) or c["name"] < u(tl_places.NAME) or any(k in c for k in m if k in columns.TIMES): faux.append((m, w, L))
    ok(f"{2 ** len(columns.COLS)} choix de colonnes × 7 largeurs : jamais de colonnes qui se croisent", not faux, faux[:2])
    columns.show(columns.TIMES)
def titre(x): r = chan(); m0, m1 = T.marker_band(r); return r.x + x, r.y + (m0 + m1) / 2 + 3
def droit(k):
    def f(): c = cc(); X["m"] = titre({"MODE": c["mode"] + 8, "NUM": T.px(tl_places.NUM + 3), "PARENT": c["parent"] + 10}[k] if k != "IN" else c["IN"] + 8); clic(*X["m"], "RIGHTMOUSE")
    return f
def vise(k): return lambda: ok(f"clic droit sur le titre : la colonne visée est {k}", columns.under == k, columns.under)
def masque_mode(): N.columns(do="TOGGLE", col="MODE")
def mode_vu():
    c = cc(); ok("Mode masqué : le nom gagne sa place", "mode" not in c and "fx" in c and c["name"] > X["nom"], (c["name"], X["nom"]))
    ok("le choix est écrit dans les préférences du kit", scripts.store(columns.FILE, {})[1].get("masquees") == sorted(columns.hidden), scripts.store(columns.FILE, {}))
def avant(): X["nom"], X["mode"], X["cube"] = cc()["name"], cc()["mode"], cc()["cube"]
def ancienne_place():
    x, y = ligne("Rectangle"); X["o"] = O("Rectangle").get("ak_3d"); clic(chan().x + X["cube"], y)
def rien_la(): ok("un clic à l'ancienne place du cube ne met pas le calque en 3D", O("Rectangle").get("ak_3d") == X["o"], O("Rectangle").get("ak_3d"))
def cube(): x, y = ligne("Rectangle"); clic(chan().x + cc()["cube"], y)
def cube_vu(): ok("le cube suit sa nouvelle place", bool(O("Rectangle").get("ak_3d")) != bool(X["o"]), O("Rectangle").get("ak_3d")); touche("Z", oskey=True)
def f4(): touche("F4", "DOPESHEET_EDITOR")
def f4_vu(want): return lambda: ok(f"F4 : {want}", {k for k in ("OPTIONS", "MODE", "MATTE") if k not in columns.hidden} == want, columns.hidden)
def num0(): x, y = ligne("Rectangle"); X["tw"] = T.is_unfolded(O("Rectangle")), bool(T.shown(O("Rectangle"))); clic(chan().x + T.px(tl_places.TWIRL), y)
def num1(): ok("numéro et étiquette masqués : la flèche se déplie à sa nouvelle place", bool(T.shown(O("Rectangle"))) != X["tw"][1] or T.is_unfolded(O("Rectangle")) != X["tw"][0]); T.show(O("Rectangle"), {"location"})
def chrono0(): col("Rectangle", skin.K_NEXT, "location"); X["f"] = S().frame_current
def val0(): return tire(chan().x + T.value_boxes(O("Rectangle"), "location")[0][2] + 4, ligne("Rectangle", "location")[1], T.px(30))
def val1(): ok("numéro et étiquette masqués : la valeur se tire à sa nouvelle place", abs(O("Rectangle").location.x - X["lx"]) > .01, (O("Rectangle").location.x, X["lx"])); touche("Z", oskey=True)
def bornes(n="Rectangle"): return T.span_of(O(n), S())
def cles(n="Rectangle"): return sorted({round(k.co.x) for fc in T.all_curves([O(n)]) for k in fc.keyframe_points})
def cellule(nom, k): return chan().x + cc()[k] + T.px(20), ligne(nom)[1]
def tirer(k, dx, **m): return lambda: tire(*cellule("Rectangle", k), T.px(dx), **m)
def voir(nom, f): return lambda: ok(nom, f(), (bornes(), cles(), columns.stretched(O("Rectangle"))))
def annule(): touche("Z", oskey=True)
def tape(k, v, nom="Rectangle", dossier=False):
    def f():
        with C.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=chan()): N.col_type("EXEC_DEFAULT", True, col=k, name=nom, folder=dossier, value=v)
    return f
def clique(k): return lambda: clic(*cellule("Rectangle", k))
def boite(): shot("saisie")(); esc()
def lot():
    c = next(q for q in bpy.data.collections if q.name.startswith("Lot")); r = dossiers_lus.span(c, S()); tape("IN", "10" if S().ak_frames else "0:00:00:10", c.name, True)()
    z = dossiers_lus.span(c, S()); ok("Entrée d'un dossier tapée : son contenu suit", z[0] == S().frame_start + 10 and z[1] - z[0] == r[1] - r[0] and T.span_of(O("Ellipse"), S())[0] == S().frame_start + 10, (r, z))
    tape("DUR", "20", c.name, True)(); z = dossiers_lus.span(c, S()); ok("Durée d'un dossier tapée", z[1] - z[0] + 1 == 20, z)
def verrou(): O("Rectangle").hide_select = True; X["b"] = bornes(); clic(*cellule("Rectangle", "IN"))
def verrou2(): ok("un calque verrouillé ne se tire pas", bornes() == X["b"]); O("Rectangle").hide_select = False
def fini(): columns.show(columns.TIMES)
def bouton(n): return lambda: clic(chan().x + T.px(columns.EDGE + columns.STEP * n), chan().y + T.px(8))
if os.environ.get("AK_IMAGES"):
    def ech(v):
        def f(): bpy.context.preferences.view.ui_scale = v
        return f
    TOUT = ()
    MIN = [k for k, _n in columns.COLS if k != "LABEL"]
    vu = lambda n, *q: [*q, *[rien] * 6, shot(n), rien]
    deroule([scene, *vu("defaut"), *vu("minimal", pose(*MIN, "LABEL")), *vu("tout", pose(*TOUT)), *vu("menu", droit("IN")), esc, rien, *vu("sans_cache", pose("MATTE", "OPTIONS", "DUR", "STRETCH")),
             ech(1.25), *[rien] * 4, *vu("tout_125", pose(*TOUT)), *vu("defaut_125", pose(*columns.TIMES)), ech(1), fini])
else:
    deroule([scene, rien, rien, places, rien, avant, droit("MODE"), rien, rien, shot("menu"), vise("MODE"), esc, rien, droit("NUM"), rien, vise("NUM"), esc, rien, masque_mode, rien, rien, mode_vu, ancienne_place, rien, rien, rien_la, cube, rien, rien, cube_vu, rien,
             pose(*columns.TIMES), rien, f4, rien, f4_vu({"OPTIONS"}), f4, rien, f4_vu({"MODE", "MATTE"}), f4, rien, f4_vu({"OPTIONS", "MODE", "MATTE"}),
             bouton(2), rien, rien, lambda: ok("bouton du bas : Entrée, Sortie, Durée et Étirement s'affichent", not set(columns.TIMES) & columns.hidden, columns.hidden), bouton(2), rien, rien, lambda: ok("un second clic les masque", set(columns.TIMES) <= columns.hidden, columns.hidden),
             pose("NUM", "LABEL", *columns.TIMES), rien, rien, num0, rien, rien, num1, rien, chrono0, lambda: X.update(lx=O("Rectangle").location.x), ("G", val0), rien, rien, val1, rien,
             pose("MATTE"), rien, rien, ("G", tirer("IN", 10)), rien, voir("tirer Entrée de 10 px : 10 images plus tard, clés comprises", lambda: bornes() == (30, 79) and cles() == [30, 55, 79]), annule, rien, voir("annuler", lambda: bornes() == (20, 69) and cles() == [20, 45, 69]),
             ("G", tirer("OUT", -10, alt=True)), rien, voir("Alt sur Sortie : seul ce bord bouge", lambda: bornes() == (20, 59) and cles() == [20, 45, 69]), annule, rien,
             ("G", tirer("DUR", 50)), rien, voir("tirer Durée de 50 : le calque et ses clés s'étirent", lambda: bornes() == (20, 119) and cles() == [20, 70, 118] and columns.stretched(O("Rectangle")) == 200), annule, rien, voir("annuler l'étirement", lambda: bornes() == (20, 69) and columns.stretched(O("Rectangle")) == 100),
             clique("IN"), rien, rien, boite, rien, rien, tape("IN", "+5"), rien, voir("taper +5", lambda: bornes() == (25, 74) and cles() == [25, 50, 74]), tape("OUT", "0:00:02:19"), rien, voir("taper une sortie", lambda: bornes()[1] == S().frame_start + 69), tape("IN", str(20 - S().frame_start)), rien,
             tape("STRETCH", "200 %"), rien, voir("taper 200 %", lambda: bornes() == (20, 119)), tape("STRETCH", "100"), rien, voir("revenir à 100 %", lambda: bornes() == (20, 69) and cles() == [20, 45, 69]),
             tape("IN", "bof"), voir("un texte qui n'est pas un temps ne change rien", lambda: bornes() == (20, 69)), lot, verrou, rien, rien, verrou2, fini])
