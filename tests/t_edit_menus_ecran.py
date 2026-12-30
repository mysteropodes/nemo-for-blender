"""Le mode Edit : ses menus, ses commandes, un projet vide, une compo supprimée, l'enregistrement et la réouverture, le passage à Animation 2D et à Motion"""
import os, sys
sys.path.insert(0, os.environ["AK_TESTS"])
import bpy
from ecran import *
from bl_ext.user_default.nemo_kit import comp, edit_clips as ec, edit_commandes as K, edit_fondu as ef, edit_mode as M, edit_range as er
from bl_ext.user_default.nemo_kit.edit_plan import trouve
C, V = bpy.context, {}
calme = quand(lambda: M.vue.vise is None, 2)


def ici(): z = M.zone(); return bpy.context.temp_override(window=z[0], area=z[1], region=z[2])
def fait(do, i=""):
    def f():
        with ici(): bpy.ops.nemo_kit.edit_fait(do=do, i=i)
    return f
def menu(nom):
    """Dessine ce menu pour de vrai, et le referme"""
    def f():
        with ici(): bpy.ops.wm.call_menu(name=nom)
    return [f, rien, lambda: touche("ESC", "NODE_EDITOR"), rien]
def d(): return er.lis()
def e(n): return next(q["id"] for q in d()["edits"] if M.scene_de(q["id"]).name.startswith(n))
def edit(): return any(a.type == "NODE_EDITOR" for a in W().screen.areas)


def debut():
    bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=10, color=(0, 0, 0), mode="2D")
    S().name = "Un"; bpy.ops.nemo_kit.edit(); bpy.ops.ed.undo_push(message="Début")
def c0(): ok("une compo vide s'ouvre dans le plan", M.on() and len(d()["edits"]) == 1 and M.montage(e("Un")).clips == [], d())
def remplit():
    s = S(); L = []
    for n, c in (("a", (.8, .1, .1, 1)), ("b", (.1, .7, .2, 1))):
        p = os.path.join(OUT, n + ".png"); i = bpy.data.images.new(n, 640, 360); i.generated_color = c; i.filepath_raw, i.file_format = p, "PNG"; i.save(); bpy.data.images.remove(i); L.append(bpy.data.images.load(p))
    with ef.geste(C, s): V["a"], V["b"] = ec.pose(C, L[0], s.frame_start, 1).name, ec.pose(C, L[1], s.frame_start + 100, 1).name
    t = ec.nouveau(s, "Deux"); q = er.montage(t, 400, 90)
    W().scene = t
    with ef.geste(C, t): ec.pose(C, L[1], t.frame_start, 1)
    p = er.mesure(); p.relier(e("Un"), q["id"]); p.englober([trouve(d(), e("Un")), q], set()); er.ecris(); W().scene = s
    bpy.ops.ed.undo_push(message="Rempli"); M.redessine()
def choisi(*q): return lambda: M.choisit([(x,) if isinstance(x, str) else x for x in q])
def film(): return S().get(er.FILM)


def c1(): ok("Voir le film : la vue montre la compo de la zone", film() is not None, S().name)
def c2(): ok("encore : retour au montage", film() is None and S().name == "Un", S().name)
def c3(): ok("couper à la tête de lecture", len(M.montage(e("Un")).clips) == 3, [(c.nom, c.a, c.b) for c in M.montage(e("Un")).clips])
def c4():
    L = sorted((c.a, c.b) for c in M.montage(e("Un")).clips); ok("supprimer et refermer le trou", len(L) == 2 and L[1][0] == L[0][1] + 1, L)
def c5(): ok("la compo supprimée quitte le plan", len(d()["edits"]) == 1 and not d()["liens"], d())
def supprime():
    comp.drop_scene(next(s for s in bpy.data.scenes if s.name.startswith("Deux"))); er.propre(); M.redessine()
def en2d(): bpy.ops.nemo_kit.mode2d(on=True)
def c6(): ok("Animation 2D : la timeline revient", not M.on() and not edit() and S().ak_2d)
def c7(): ok("retour dans Edit : le plan est toujours là", M.on() and edit() and not S().ak_2d and len(d()["edits"]) >= 1, d())
def enregistre():
    V["d"] = repr(d()); p = os.path.join(OUT, "menus.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p, load_ui=True)
def c8(): ok("rouvert : la timeline, et le plan gardé", not M.on() and not edit() and any(a.type == "DOPESHEET_EDITOR" for a in W().screen.areas) and repr(d()) == V["d"], (M.on(), [a.type for a in W().screen.areas], repr(d()), V["d"]))
def c9(): ok("et Edit s'ouvre encore", M.on() and edit())
def commandes():
    """Aucune commande ne tombe, quoi qu'il y ait de choisi"""
    faute = []
    for q in ([], [(e("Un"),)], [("clip", e("Un"), V["b"])], [(k["id"],) for k in d()["cartes"][:1]]):
        for do in ("MOINS", "PLUS", "TOUT", "AIMANT", "AIMANT", "RANGER", "DEBUT", "V", "H", "V"):
            M.choisit(list(q))
            try: fait(do)()
            except Exception as x: faute.append((do, q, str(x)[-200:]))
    ok("les commandes marchent avec n'importe quel choix", not faute, faute)


Q = [debut, rien, quand(lambda: M.E["vu"], 2), c0, remplit, rien, rien, *menu("AK_MT_edit_vide"), choisi(*[]), lambda: M.choisit([("clip", e("Un"), V["b"])]), *menu("AK_MT_edit_element"), *menu("AK_MT_edit_transition"),
     lambda: M.choisit([(e("Un"),)]), *menu("AK_MT_edit_element"), lambda: M.choisit([(d()["zones"][-1]["id"],)]), *menu("AK_MT_edit_element"), lambda: M.choisit([(d()["liens"][0]["id"],)]), *menu("AK_MT_edit_transition"), shot("edit_menus"),
     commandes, calme, fait("FILM"), rien, c1, fait("FILM"), rien, c2, lambda: (S().frame_set(S().frame_start + 150), M.choisit([("clip", e("Un"), V["b"])])), fait("COUPER"), rien, c3, lambda: M.choisit([("clip", e("Un"), V["a"])]), fait("REFERMER"), rien, c4,
     supprime, rien, c5, en2d, rien, rien, c6, lambda: bpy.ops.nemo_kit.edit(), rien, rien, c7, enregistre, *[rien] * 5, c8, lambda: bpy.ops.nemo_kit.edit(), rien, rien, c9]
lance(Q)
