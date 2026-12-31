"""Le mode Edit et les volets autour : tirer depuis Projet, Liste d'effets et Assets, faire entrer un son, tracer une zone, écrire une note, lire le film"""
import math, os, struct, sys, wave
sys.path.insert(0, os.environ["AK_TESTS"])
import bpy
from ecran import *
from bl_ext.user_default.nemo_kit import edit_apercu, edit_assets, edit_clips as ec, edit_fondu as ef, edit_mode as M, edit_place as pl, edit_range as er, fx_choisis as K, fx_pile, fx_vitrine as X, panes, projet_lu as P, projet_zones as Z_
from bl_ext.user_default.nemo_kit.edit_plan import trouve
C, V = bpy.context, {}
at = [rien] * 3


def debut():
    K.forget(); K.choix.now = {k: list(v) if isinstance(v, list) else v for k, v in K.choix.start.items()}
    bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=10, color=(0, 0, 0), mode="2D")
    s = S(); s.name = "Un"; s[ec.MONTAGE] = 1
    for n, c in (("rouge", (.8, .1, .1, 1)), ("vert", (.1, .7, .2, 1)), ("bleu", (.1, .2, .9, 1))):
        p = os.path.join(OUT, n + ".png"); i = bpy.data.images.new(n, 640, 360); i.generated_color = c; i.filepath_raw, i.file_format = p, "PNG"; i.save(); bpy.data.images.remove(i); V[n] = bpy.data.images.load(p)
    V["ton"] = os.path.join(OUT, "ton.wav")
    with wave.open(V["ton"], "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i * .3))) for i in range(24000)))
    with ef.geste(C, s): V["a"], V["b"] = ec.pose(C, V["rouge"], s.frame_start, 1).name, ec.pose(C, V["vert"], s.frame_start + 100, 1).name
    C.window_manager.ak_fx_search = ""; C.window_manager.ak_fx_vue = "FAV"; panes.show(C, "Propriétés", "R"); P.stale(); panes.show(C, "Projet", "L")
    bpy.ops.nemo_kit.edit(); bpy.ops.ed.undo_push(message="Début")


def pt(x, y): r = G("NODE_EDITOR", "WINDOW"); u = M.u(); return r.x + x * u, r.y + r.height - y * u
def un(): return er.lis()["edits"][0]["id"]
def plan(nom, part=.5): b = M.place(er.mesure(), un()).boite(M.montage(un()).clip(nom)); return pt(b[0] + b[2] * part, b[1] + b[3] * .6)
def fin(): b = M.place(er.mesure(), un()).boite(M.montage(un()).clip(V["b"])); return pt(b[0] + b[2] + 5, b[1] + b[3] * .6)
def vide(): return pt(M.vue.W * .5, M.vue.H - 30)
def media(n): r = G("NLA_EDITOR", "UI"); q = Z_.box(r, "ROW", next(x for x in P.everything() if x.name == n).key); return r.x + q[0] + 110, r.y + (q[1] + q[3]) / 2
def volet(c): return next(r for a in W().screen.areas if panes.side_of(a) == c for r in a.regions if r.type == "UI")
def tuile(v, c, k): r = volet(c); q = next(z for z in v.shelf.zones[r.as_pointer()] if z[4:] == ("TILE", k)); return r.x + (q[0] + q[2]) / 2, r.y + (q[1] + q[3]) / 2
def prete(v, c): return quand(lambda: any(z[4] == "TILE" for z in v.shelf.zones.get(volet(c).as_pointer(), ())), 3, 60)
def tiree(de, vers, pendant=None, nom=""):
    def f():
        (a, b), (x, y) = de(), vers()
        return [lambda: ev(a - 3, b), lambda: ev(a, b), rien, lambda: ev(a, b, "LEFTMOUSE", "PRESS"), *[(lambda q=q: ev(a + (x - a) * q / 5, b + (y - b) * q / 5)) for q in range(1, 6)], rien, *([shot(nom)] if nom else []), *([pendant] if pendant else []), lambda: ev(x, y, "LEFTMOUSE", "RELEASE"), rien, rien, rien]
    return geste(f)
def vu(): m = M.montage(un()); return [(c.nom, c.a - m.debut, c.b - m.debut, c.genre, c.piste) for c in m.clips]
kinds = lambda n: [q[1] for q in fx_pile.stack(O(n))]
cle = lambda k, **m: lambda: touche(k, "NODE_EDITOR", **m)


def c1(): ok("tiré du projet sur le montage : un plan de plus, à la suite", any(n.startswith("bleu") and a == 200 for n, a, *_r in vu()), vu())
def c2(): ok("tiré du projet dans le vide : une carte de plus", len(er.lis()["cartes"]) == V["n"] + 1, er.lis()["cartes"])
def c3(): ok("un effet se voit sur le plan avant qu'on lâche", kinds(V["a"]) == ["glow"], kinds(V["a"]))
def c4(): ok("lâché, il reste, une seule fois", kinds(V["a"]) == ["glow"], kinds(V["a"]))
def c5(): ok("une transition se voit sur la coupe avant qu'on lâche", O(V["b"]).get(ec.PASSAGE) is not None and S().frame_current > S().frame_start + 80, (S().frame_current, vu()))
def c6(): q = O(V["b"]).get(ec.PASSAGE); ok("lâchée, elle reste", q is not None and q["g"] == "iris", q and q.to_dict())
def c7(): m = vu(); ok("un son entre dans le montage", any(q[3] == "SOUND" for q in m), m)
def c8(): z = er.lis()["zones"]; ok("Z et tirer trace une zone", len(z) == V["z"] + 1, z)
def c9(): ok("N et cliquer écrit une note", len(er.lis()["notes"]) == 1, er.lis()["notes"])
def c10(): ok("Espace lit", C.screen.is_animation_playing or W().screen.is_animation_playing)
def c11(): ok("Espace arrête", not W().screen.is_animation_playing)
def c12(): ok("Tab rouvre le montage", M.vue.ouvert == un(), M.vue.ouvert)
def c13(): ok("Tab : au plan pour piocher", M.vue.ouvert is None and M.E["piocher"] == un(), (M.vue.ouvert, M.E["piocher"]))


def importe():
    x, y = plan(V["a"]); z = M.zone(); r = z[2]; m = M.place(er.mesure(), un()); M.E["clic"] = ((x - r.x) / M.u(), m.y + m.h - 8)
    with bpy.context.temp_override(window=z[0], area=z[1], region=r): bpy.ops.nemo_kit.edit_importe(filepath=V["ton"])
def trace():
    x, y = pt(M.vue.W - 260, M.vue.H - 110); return [lambda: ev(x, y), lambda: ev(x, y, "LEFTMOUSE", "PRESS"), *[(lambda q=q: ev(x + q * 50, y - q * 20)) for q in range(1, 5)], lambda: ev(x + 200, y - 80, "LEFTMOUSE", "RELEASE"), *at]


deroule([esc, debut, *[rien] * 6, quand(lambda: M.E["vu"], 2), quand(lambda: not P.waiting() and Z_.box(G("NLA_EDITOR", "UI"), "ROW", next(x for x in P.everything() if x.name == "bleu.png").key), 5, 60),
         tiree(lambda: media("bleu.png"), fin, None, "edit_projet"), c1, lambda: V.update(n=len(er.lis()["cartes"])), tiree(lambda: media("vert.png"), vide), c2,
         prete(X, "R"), tiree(lambda: tuile(X, "R", "glow"), lambda: plan(V["a"]), c3, "edit_effet"), c4,
         lambda: panes.show(C, "Assets", "L"), *at, prete(edit_assets, "L"), tiree(lambda: tuile(edit_assets, "L", "t:iris"), lambda: plan(V["b"], .1), c5, "edit_asset"), c6,
         importe, *at, c7, lambda: V.update(z=len(er.lis()["zones"])), cle("Z"), geste(trace), c8, cle("N"), rien, geste(lambda: presse(*vide())), rien, c9, shot("edit_note"), cle("ESC"), rien, cle("ESC"), *at,
         cle("SPACE"), *at, c10, cle("SPACE"), *at, c11, lambda: M.entre(C, un()), quand(lambda: M.vue.vise is None, 2), cle("TAB"), quand(lambda: M.vue.vise is None, 2), c13, cle("TAB"), quand(lambda: M.vue.vise is None, 2), c12, shot("edit_fin")])
