"""Le mode Edit à la souris : choisir, tirer, rogner, couper, relier, enfermer, ouvrir en grand, poser un asset, annuler"""
import os, sys
sys.path.insert(0, os.environ["AK_TESTS"])
import bpy
from ecran import *
from bl_ext.user_default.nemo_kit import edit_apercu, edit_clips as ec, edit_commandes, edit_fondu as ef, edit_mode as M, edit_place as pl, edit_range as er, edit_vignettes
C = bpy.context
V = {}


def media(n, c):
    """Une image de couleur, écrite dans le dossier d'essai"""
    p = os.path.join(OUT, n + ".png")
    i = bpy.data.images.new(n, 640, 360)
    i.generated_color = c
    i.filepath_raw, i.file_format = p, "PNG"
    i.save()
    bpy.data.images.remove(i)
    return bpy.data.images.load(p)


def debut():
    bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=10, color=(0, 0, 0), mode="2D")
    s = S(); s.name = "Un"; s[ec.MONTAGE] = 1
    V["I"] = [media(f"m{i}", c) for i, c in enumerate(((.8, .1, .1, 1), (.1, .7, .2, 1), (.1, .2, .9, 1), (.9, .8, .1, 1)))]
    with ef.geste(C, s):
        V["a"], V["b"] = ec.pose(C, V["I"][0], s.frame_start, 1).name, ec.pose(C, V["I"][1], s.frame_start + 100, 1).name
    d = ec.nouveau(s, "Deux"); W().scene = d
    with ef.geste(C, d):
        ec.pose(C, V["I"][2], d.frame_start, 1)
    W().scene = s
    V["n"] = [x.name for x in bpy.data.scenes]
    bpy.ops.nemo_kit.edit()
    bpy.ops.ed.undo_push(message="Début")                   # un essai ne passe pas par les boutons : Blender ne garde pas de pas tout seul


def P(): return er.mesure()
def E(i): return P().d["edits"][i]
def pt(x, y):
    """Un point du plan, en pixels de la fenêtre"""
    r = G("NODE_EDITOR", "WINDOW"); u = M.u()
    return r.x + x * u, r.y + r.height - y * u
def plan(i, nom, part=.5):
    """Le milieu d'un plan"""
    L, m = M.place(P(), i), M.montage(i)
    b = L.boite(m.clip(nom))
    return pt(b[0] + b[2] * part, b[1] + b[3] * .6)
def cadre(i):
    from bl_ext.user_default.nemo_kit.edit_plan import trouve
    return M.vue.ecran(P().rect(trouve(P().d, i)))
def bouge(a, b, **m):
    """Presse en a(), va en b(), lâche"""
    def f(q):
        def g():
            (x0, y0), (x1, y1) = V.setdefault("de", a()), V.setdefault("vers", b())
            if q == 0: ev(x0 - 6, y0); ev(x0, y0, **m)
            elif q == 1: ev(x0, y0, "LEFTMOUSE", "PRESS", **m)
            elif q < 6: ev(x0 + (x1 - x0) * (q - 1) / 4, y0 + (y1 - y0) * (q - 1) / 4, **m)
            else: ev(x1, y1, "LEFTMOUSE", "RELEASE", **m); V.pop("de"); V.pop("vers")
        return g
    return [lambda: (V.pop("de", 0), V.pop("vers", 0)), *(f(q) for q in range(7)), rien]
def vu(i): m = M.montage(i); return [(c.nom, c.a - m.debut, c.b - m.debut, c.piste) for c in m.clips]


def c0():
    ok("la timeline devient le bac à sable", M.zone() is not None and not any(a.type == "DOPESHEET_EDITOR" for a in W().screen.areas))
    d = er.lis(); V["e1"], V["e2"] = (e["id"] for e in d["edits"])
    ok("les compos sont des montages, les images des cartes", len(d["edits"]) == 2 and len(d["cartes"]) == 4, d)
def c1():
    ok("clic : le plan est choisi, et son calque aussi", M.sel == [("clip", V["e1"], V["b"])] and C.object.name == V["b"], (M.sel, C.object))
def c2():
    m = vu(V["e1"]); ok("tirer un plan le déplace", any(n == V["b"] and a > 110 for n, a, _b, _p in m), m); V["avant"] = m
def c3():
    m = vu(V["e1"]); ok("annuler le remet", any(n == V["b"] and a == 100 for n, a, _b, _p in m), m)
def c4():
    m = vu(V["e1"]); ok("tirer un bord rogne", any(n == V["b"] and a == 100 and b < 185 for n, a, b, _p in m), m)
def c5():
    L = er.lis()["liens"]; ok("tirer le rond relie deux montages", len(L) == 1 and (L[0]["a"], L[0]["b"]) == (V["e1"], V["e2"]), L)
def c6():
    z = [z for z in er.lis()["zones"] if z["compo"]]
    ok("enfermer deux montages fait une compo", len(z) == 1 and M.scene_de(z[0]["id"]) is not None, z)
    V["z"] = z[0]["id"] if z else None
    s = M.scene_de(V["z"]); ok("le film enchaîne les deux montages", [c.nom for c in sorted(ec.lis(s).clips, key=lambda c: c.a)] == ["Un", "Deux 1"], [c.nom for c in ec.lis(s).clips])
def c7():
    ok("le montage s'ouvre en grand", M.vue.ouvert == V["e1"] and M.vue.e == 1, (M.vue.ouvert, M.vue.e))
def c8():
    m = vu(V["e1"]); ok("l'outil Couper coupe", len(m) == 3, m)
def c9():
    m = vu(V["e1"]); ok("Suppr retire le plan", len(m) == 2, m)
def c10():
    ok("Échap revient au bac à sable", M.vue.ouvert is None and M.vue.e == 0, (M.vue.ouvert, M.vue.e))
def c11():
    m = vu(V["e2"]); ok("une carte lâchée sur un montage s'y pose", len(m) == 2, m)
def c12():
    ok("pendant le survol, la vue montre déjà le titre", edit_apercu._S["cle"] is not None and any(o.type == "FONT" for o in S().objects), edit_apercu._S)
    V["bas"] = vu(V["e2"]); ok("l'aperçu n'est pas un plan", len(V["bas"]) == 2, V["bas"])
def c13():
    ok("Échap : il n'en reste rien", edit_apercu._S["cle"] is None and not any(o.type == "FONT" for o in M.scene_de(V["e2"]).objects))
def c14():
    ok("lâché : le titre est posé au-dessus", any(o.type == "FONT" for o in M.scene_de(V["e2"]).objects), vu(V["e2"]))
    ok("ce qui était dessous n'a pas bougé", [q for q in vu(V["e2"]) if q[0] != "Titre"] == V["bas"], (vu(V["e2"]), V["bas"]))
def c15():
    l = er.lis()["liens"][0]; ok("une transition lâchée sur la flèche la change", l["k"] == "volet", l)
def c16():
    ok("quitter rend la timeline", any(a.type == "DOPESHEET_EDITOR" for a in W().screen.areas) and not M.on())


def rond(): x, y, w, h = cadre(V["e1"]); return pt(x + w + 12, y + h / 2)
def corps(i): x, y, w, h = cadre(i); return pt(x + w / 2, y + h * .7)
def onglet(i): x, y, _w, _h = cadre(i); return pt(x + 14, y - 10)
def tient(cle, ou, lache):
    """Glisse un asset : le geste part du volet, dont la place dépend de la fenêtre ; on lance donc la commande de la vignette"""
    def a():
        x, y = V["x"] = ou(); ev(x - 60, y)
        z = M.zone()
        with bpy.context.temp_override(window=z[0], area=z[1], region=z[2]): bpy.ops.nemo_kit.edit_tient("INVOKE_DEFAULT", key=cle)
    return [a, lambda: ev(V["x"][0] - 20, V["x"][1]), lambda: ev(*V["x"]), lambda: ev(V["x"][0] + 1, V["x"][1])] + ([lambda: ev(*V["x"], "LEFTMOUSE", "RELEASE"), rien] if lache else [])
def cle(k, **m): return lambda: touche(k, "NODE_EDITOR", **m)
calme = quand(lambda: M.vue.vise is None, 2)

lance([debut, rien, rien, quand(lambda: M.E["vu"], 2), c0, shot("edit_1"),
       lambda: clic(*plan(V["e1"], V["b"])), rien, c1,
       *bouge(lambda: plan(V["e1"], V["b"]), lambda: (plan(V["e1"], V["b"])[0] + 40, plan(V["e1"], V["b"])[1])), c2, lambda: bpy.ops.ed.undo(), rien, c3,
       *bouge(lambda: plan(V["e1"], V["b"], .99), lambda: plan(V["e1"], V["b"], .6)), c4,
       lambda: clic(*onglet(V["e1"])), rien, *bouge(rond, lambda: corps(V["e2"])), c5,
       lambda: clic(*onglet(V["e1"])), lambda: clic(*onglet(V["e2"]), shift=True), rien, lambda: commande(*corps(V["e2"]), "G"), rien, c6, cle("F"), calme, shot("edit_2"),
       lambda: M.entre(C, V["e1"]), calme, rien, c7, shot("edit_3"), cle("C"), lambda: clic(*plan(V["e1"], V["a"], .5)), rien, c8, cle("V"), lambda: clic(*plan(V["e1"], V["a"], .3)), rien, cle("DEL"), rien, c9,
       cle("ESC"), calme, c10, *bouge(lambda: corps(er.lis()["cartes"][3]["id"]), lambda: (corps(V["e2"])[0] + 10, plan(V["e2"], vu(V["e2"])[0][0])[1])), c11,
       *tient("a:monte", lambda: plan(V["e2"], vu(V["e2"])[0][0]), False), rien, c12, shot("edit_4"), cle("ESC"), rien, c13, *tient("a:monte", lambda: plan(V["e2"], vu(V["e2"])[0][0]), True), c14,
       *tient("t:volet", lambda: pt(*__import__("bl_ext.user_default.nemo_kit.edit_dessin", fromlist=["x"]).courbe(P(), er.lis()["liens"][0]).m), True), c15, shot("edit_5"),
       lambda: bpy.ops.nemo_kit.open_space(name="Motion"), rien, c16])
