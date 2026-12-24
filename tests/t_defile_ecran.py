"""PART=1 fil, 2 fil vers le haut, 3 glisser un calque, 4 molette, œil et rectangle. Beaucoup de calques : la liste défile quand on tire un fil, un calque, l'œil ou le rectangle vers le haut ou le bas, et à la molette pendant le geste"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import tl_defile, multiparent as mp, folders, folders_ops
N = 40; D = "DOPESHEET_EDITOR"
C = lambda: next(r for r in A(D).regions if r.type == "CHANNELS")
def borne():
    r = C()
    with bpy.context.temp_override(window=W(), area=A(D), region=r): return r.y + T.foot(r)[1], r.y + T.marker_band(r)[0]
def ordre(): return [r[1].name for r in T.tree_rows(bpy.context) if r[0] == "OBJ"]
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        for i in range(N): bpy.ops.nemo_kit.add_layer(kind="NULL"); bpy.context.object.name = f"L{i:02d}"
        T.pick(bpy.context, [])
    S().ak_defile = 0
def vue_liste():
    b, h = borne(); return [n for n in ordre() if b < ligne(n)[1] < h]
def colx(k="parent"): return C().x + skin.cols(C())[k]
def pose(x, y): return lambda: ev(x() if callable(x) else x, y() if callable(y) else y)
def appui(x, y): return [lambda: (ev(x() - 5, y()), ev(x(), y())), lambda: ev(x(), y(), "LEFTMOUSE", "PRESS")]
def lache(): e = R["m"]; ev(*e, "LEFTMOUSE", "RELEASE")
def va(x, y):
    def f(): R["m"] = x(), y(); ev(*R["m"])
    return f
bas, haut = lambda: borne()[0] + 4, lambda: borne()[1] - 4
milieu = lambda: sum(borne()) / 2
attend = [rien] * 14
def defile(txt, test): return lambda: ok(txt, test(S().ak_defile), S().ak_defile)
def garde(k): return lambda: R.__setitem__(k, S().ak_defile)
# --- fil de parent, du premier calque à un calque caché tout en bas
px = lambda: colx() + T.px(8)
def premier(): return ordre()[0]
def y_de(i): return lambda: ligne(ordre()[i])[1]
def fil_tient():
    x0, y0, x1, y1 = T.whip; ok("le départ du fil reste sur sa ligne", abs(C().y + y0 - ligne(R["un"])[1]) < 2, (y0, ligne(R["un"])[1] - C().y)); ok("ce calque n'est plus à l'écran", R["un"] not in vue_liste())
def vise():
    v = vue_liste(); R["cible"] = v[len(v) // 2]; R["m"] = px(), ligne(R["cible"])[1]; ev(*R["m"])
def en_bas(v):
    """Au ralenti, la liste est déjà au bout avant le premier relevé : descendre encore ne change rien"""
    r = G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=r): T.scroll(bpy.context, r, v + 50)
    d, S().ak_defile = S().ak_defile, v; return d == v
def relie(): o = O(R["un"]); ok("parent = le calque visé, caché au départ", o.parent == O(R["cible"]) and ordre().index(R["cible"]) > R["n"], (o.parent and o.parent.name, R["cible"], R["n"]))
P = os.environ.get("PART", "1"); Q = [debut, rien, rien, lambda: R.update(un=premier(), n=len(vue_liste())), lambda: ok("il y a plus de calques que de place", len(vue_liste()) < N - 8, len(vue_liste()))]
if P == "1": Q += [*appui(px, y_de(0)), va(px, milieu), rien, defile("au milieu, rien ne défile", lambda v: v == 0), va(px, bas), *attend, defile("fil tiré en bas : la liste descend", lambda v: v > 40), shot("fil"), garde("d"), *attend,
     lambda: ok("elle continue, souris immobile", S().ak_defile > R["d"] or en_bas(R["d"]), (R["d"], S().ak_defile)), fil_tient, va(px, milieu), garde("d"), rien, rien, rien, lambda: ok("elle s'arrête quand on revient au milieu", S().ak_defile == R["d"], (R["d"], S().ak_defile)),
     vise, rien, lache, rien, rien, relie, lambda: ok("plus de fil à l'écran", T.whip is None)]
# --- puis vers le haut, fil lâché hors de la liste
if P == "2": Q += [lambda: S().__setattr__("ak_defile", 300), rien, lambda: R.update(un=vue_liste()[3]), *appui(px, lambda: ligne(R["un"])[1]), va(px, milieu), va(px, haut), *attend, defile("fil tiré en haut : la liste remonte", lambda v: v < 290), *attend, *attend, *attend, *attend,
      defile("jusqu'à la première ligne, pas plus loin", lambda v: v == 0), va(px, lambda: borne()[0] - 30), lache, rien, lambda: ok("lâché hors de la liste : pas de parent", O(R["un"]).parent is None, O(R["un"]).parent)]
# --- glisser un calque
nx = lambda: C().x + T.px(tl_places.NAME + 20)
def range_():
    L = ordre(); v = vue_liste(); R["voisin"] = v[len(v) // 2]; R["m"] = nx(), ligne(R["voisin"])[1] - 3; ev(*R["m"])
def a_change():
    L = ordre(); ok("le calque est rangé sous celui qu'on visait", L.index(R["un"]) == L.index(R["voisin"]) + 1 and L.index(R["un"]) > R["n"] and len(L) == N, (L.index(R["un"]), L.index(R["voisin"]), R["n"]))
if P == "3": Q += [lambda: S().__setattr__("ak_defile", 0), rien, lambda: R.update(un=premier()), *appui(nx, y_de(0)), va(nx, milieu), rien, va(nx, bas), *attend, *attend, defile("calque glissé en bas : la liste descend", lambda v: v > 40),
      lambda: ok("un trait montre où il tombera, dans la partie visible", folders_ops.drop and borne()[0] - C().y - 2 <= folders_ops.drop[0] <= borne()[1] - C().y + 2, folders_ops.drop), shot("calque"), range_, rien, lache, rien, rien, a_change,
      lambda: R.update(un=vue_liste()[4]), *appui(nx, lambda: ligne(R["un"])[1]), va(nx, milieu), va(nx, haut), *attend, *attend, *attend, *attend, *attend, defile("glissé en haut : la liste remonte jusqu'en haut", lambda v: v == 0), lache, rien, rien, lambda: ok("rangé tout en haut", ordre()[0] == R["un"], (ordre()[:2], R["un"])),
      lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z le remet à sa place", ordre()[0] != R["un"], ordre()[0])]
# --- molette pendant le geste, Échap, simple clic près du bord
def molette(s): return lambda: ev(*R["m"], s, "PRESS")
if P == "4": Q += [lambda: S().__setattr__("ak_defile", 0), rien, lambda: R.update(un=premier(), l=ordre()), *appui(nx, y_de(0)), va(nx, milieu), rien, *[molette("WHEELDOWNMOUSE")] * 3, rien, defile("molette pendant qu'on glisse : la liste descend", lambda v: v > 60), molette("WHEELUPMOUSE"), rien,
      lambda: ev(*R["m"], "ESC", "PRESS"), rien, lache, lambda: ok("Échap : rien ne bouge", ordre() == R["l"] and folders_ops.drop is None), garde("d"), lambda: clic(nx(), ligne(vue_liste()[-1])[1]), rien, rien, rien, lambda: ok("simple clic sur la dernière ligne : pas de défilement", S().ak_defile == R["d"], (R["d"], S().ak_defile))]
# --- œil peint, rectangle dans les barres
ex = lambda: C().x + T.px(skin.EYE)
if P == "4": Q += [lambda: S().__setattr__("ak_defile", 0), rien, *appui(ex, y_de(0)), va(ex, milieu), va(ex, bas), *attend, *attend, defile("œil glissé vers le bas : la liste descend", lambda v: v > 40), lache, rien,
      lambda: (lambda L, e: ok("tous les calques passés sont éteints, sans trou", len(L) > R["n"] + 1 and L == list(range(len(L))), (len(L), R["n"], e)))([i for i, n in enumerate(ordre()) if not O(n).ak_visible], S().ak_defile)]
fen = lambda: G(D, "WINDOW")
wx = lambda: fen().x + fen().width - 30
if P == "4": Q += [lambda: S().__setattr__("ak_defile", 0), lambda: [setattr(o, "ak_visible", True) for o in bpy.context.scene.objects if o.name[0] == "L"], rien, *appui(wx, lambda: borne()[1] - 12), va(wx, milieu), va(lambda: wx() - 200, bas), *attend, *attend, defile("rectangle de sélection tiré en bas : la liste descend", lambda v: v > 40), shot("cadre"), lache, rien]
deroule(Q, .12)
