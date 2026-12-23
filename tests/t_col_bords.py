"""Titres des colonnes à la souris : bord tiré, double-clic, Échap, titre déplacé, clic droit, largeurs gardées. Vraie fenêtre."""
import sys, os; from types import SimpleNamespace as NS; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import columns, col_bords, col_places, fichiers, folders, gfx, multiparent as mp, tl_colonnes as K, tl_survol
D = "DOPESHEET_EDITOR"; X = {}; photo = shot
def shot(n):
    """Fenêtre cachée : l'image lue retarde de plusieurs dessins. On en demande assez pour que la dernière soit la bonne"""
    def f():
        for _ in range(4): T.redraw(); bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        photo(n)()
    return f
def chan(): return G(D, "CHANNELS")
def size(): return {k: b - a for k, a, b in K.slots(chan())}
def borne(k): return next(b for q, _a, b in K.slots(chan()) if q == k)
def titre(x): r = chan(); m0, m1 = T.marker_band(r); return r.x + x, r.y + (m0 + m1) / 2
def usine(): columns.poser({"masquees": list(columns.TIMES)})
def scene():
    usine()
    with vue():
        for n, k in (("Fond", "SOLID"), ("Table", "NULL"), ("Grand parent", "NULL"), ("Tasse", "RECT"), ("Rond", "ELLIPSE"), ("Titre au nom vraiment très long pour la colonne", "TEXT")): bpy.ops.nemo_kit.add_layer(kind=k); bpy.context.object.name = n
        T.attach(O("Rond"), O("Grand parent")); bpy.ops.nemo_kit.track_matte(do="SET", layer="Tasse", name="Rond", i=0)
        c = folders.new(bpy.context, [O("Fond")], "Décor"); c.ak_ouvert = True; T.pick(bpy.context, [O("Tasse")])
def note(): X["s"], X["o"] = size(), list(K.order)
def tirer(k, d, **m):
    def f(): X["s"] = size(); X["x"] = borne(k); return tire(*titre(X["x"]), T.px(d), **m)
    return ("G", f)
def dit(n, f): return lambda: ok(n, f(size(), X["s"]), (X["s"], size()))
def disque(): return fichiers.store(K.FILE, {})[1]
def double(k):
    """Blender ne simule pas les doubles clics : l'outil reçoit le sien à la main"""
    def f():
        with bpy.context.temp_override(window=W(), area=A(D), region=chan()):
            r = col_bords.AK_OT_col_title.invoke(NS(), bpy.context, NS(value="DOUBLE_CLICK", type="LEFTMOUSE", mouse_region_x=borne(k), mouse_region_y=titre(0)[1] - chan().y))
        ok("double-clic sur un bord : pas de geste laissé ouvert", r == {"FINISHED"} and not tl_survol.held, r)
    return f
def tenu(): ok("bord tenu : le trait descend dans la liste, sous la souris", tl_survol.held and abs(tl_survol.edge - X["x"] - T.px(30)) <= 1, (tl_survol.edge, X["x"]))
def lache(): ev(*titre(X["x"] + T.px(30)), "LEFTMOUSE", "RELEASE")
def pousse(k, vers, **m):
    def f(): X["o"] = list(K.order); a = next((a + b) / 2 for q, a, b in K.slots(chan()) if q == k); b = next(a + 4 for q, a, _b in K.slots(chan()) if q == vers); return tire(*titre(a), b - a, **m)
    return ("G", f)
def clic_colonne(k): c = K.cols(chan()); clic(chan().x + {"MODE": c.get("mode", 0) + 10, "PARENT": c["parent"] + T.px(30)}[k], ligne("Titre au nom vraiment très long pour la colonne")[1])
def place_menu(): c = K.cols(chan()); X["cube"] = O("Tasse").get("ak_3d"); clic(chan().x + c["cube"], ligne("Tasse")[1])
def etroit():
    """Liste étroite et largeurs choisies : ce qui se voit ne dépend que de la liste"""
    class F: pass
    u, mal = T.px, []
    columns.poser({"masquees": [], "largeurs": {"PARENT": 400, "MATTE": 300, "IN": 200}})
    for w in range(200, 1400, 9):
        r = F(); r.width = u(w); a = [q[0] for q in K.slots(r)]; g = dict(K.widths); K.widths.clear(); b = [q[0] for q in K.slots(r)]; K.widths.update(g)
        if a != b: mal.append((w, a, b))
    ok("largeurs énormes : les mêmes colonnes qu'avec celles d'origine, à toutes les tailles de liste", not mal, mal[:1]); usine()
Q = [scene, rien, rien, rien, shot("origine"),
     tirer("MODE", 30, fin=False), rien, tenu, shot("bord_tenu"), lache, rien, dit("tirer le bord droit de Mode de 30 : Mode gagne 30, Cache les rend, le reste ne bouge pas", lambda a, b: a["MODE"] == b["MODE"] + T.px(30) and a["NAME"] == b["NAME"] and a["MATTE"] < b["MATTE"]),
     lambda: ok("la largeur est écrite pour les autres projets", disque().get("largeurs", {}).get("MODE") == round(size()["MODE"] / T.ui_scale(), 2), disque()),
     tirer("NAME", -40), rien, dit("bord du nom vers la gauche : Mode s'élargit, et le nom s'arrête à sa plus petite largeur", lambda a, b: a["NAME"] == T.px(189) and a["MODE"] == b["MODE"] + b["NAME"] - a["NAME"]),
     tirer("MATTE", -300), rien, dit("tiré trop loin : Cache et Mode s'arrêtent, le nom garde sa place, aucune colonne ne part", lambda a, b: list(a) == list(b) and a["MATTE"] <= T.px(col_places.LEAST["MATTE"]) and a["MODE"] <= T.px(col_places.LEAST["MODE"]) and a["NAME"] >= T.px(189)), shot("trop_loin"),
     usine, rien, tirer("MODE", 25, fin=False), rien, lambda: ev(*titre(borne("MODE")), "ESC", "PRESS"), rien, lambda: ev(*titre(borne("MODE")), "LEFTMOUSE", "RELEASE"), rien, dit("Échap : la largeur d'avant", lambda a, b: a == b and not K.widths and not tl_survol.held),
     note, double("NAME"), rien, rien, dit("double-clic sur le bord du nom : il prend la place de son plus long contenu, ou toute celle qu'il peut", lambda a, b: a["NAME"] > b["NAME"]), shot("nom_ajuste"),
     usine, rien, note, lambda: bpy.ops.nemo_kit.col_fit(col="PARENT"), rien, dit("ajuster Parent : le plus long nom tient en entier", lambda a, b: a["PARENT"] >= gfx.width("Grand parent", T.px(10)) + T.px(32) and a["NAME"] >= T.px(189)), shot("parent_ajuste"),
     usine, rien, pousse("PARENT", "MODE", fin=False), rien, lambda: ok("un titre se déplace : le trait dit où il tombera", tl_survol.title and tl_survol.title[0] == "PARENT" and tl_survol.title[2] is not None, tl_survol.title), shot("titre_deplace"),
     lambda: ev(*titre(next(a + 4 for q, a, _b in K.slots(chan()) if q == "MODE")), "LEFTMOUSE", "RELEASE"), rien, rien, lambda: ok("Parent est passé avant Mode", K.order.index("PARENT") + 1 == K.order.index("MODE") and disque()["ordre"] == K.order, K.order), shot("ordre_change"),
     lambda: clic_colonne("PARENT"), rien, rien, rien, shot("liste_parent"), esc, rien, esc, rien, place_menu, rien, rien, lambda: ok("les icônes répondent à leur nouvelle place", bool(O("Tasse").get("ak_3d")) != bool(X["cube"])), rien,
     pousse("OPTIONS", "MATTE"), rien, rien, lambda: ok("les options se déplacent aussi", K.order.index("OPTIONS") + 1 == K.order.index("MATTE"), K.order),
     lambda: bpy.ops.nemo_kit.columns(do="RESET"), rien, lambda: ok("« Colonnes d'origine » : largeurs et ordre", not K.widths and K.order == list(col_places.ORDER)),
     lambda: clic(*titre(borne("MODE") - T.px(20)), "RIGHTMOUSE"), rien, rien, rien, shot("menu"), esc, rien, etroit, rien, usine]
deroule(Q)
