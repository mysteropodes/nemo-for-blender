"""Le mode Edit à la molette : elle grossit le bac à sable, ouvre un montage et en ressort ; le bouton du milieu promène ; ailleurs, rien ne change"""
import os, sys
sys.path.insert(0, os.environ["AK_TESTS"])
import bpy
from ecran import *
from bl_ext.user_default.nemo_kit import edit_clips as ec, edit_fondu as ef, edit_mode as M, edit_range as er
from bl_ext.user_default.nemo_kit.edit_plan import trouve
C = bpy.context
V = {}


def debut():
    bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=10, color=(0, 0, 0), mode="2D")
    s = S(); s.name = "Un"; s[ec.MONTAGE] = 1
    i = bpy.data.images.new("rouge", 640, 360); i.generated_color = .8, .1, .1, 1; i.filepath_raw, i.file_format = os.path.join(OUT, "rouge.png"), "PNG"; i.save()
    with ef.geste(C, s):
        ec.pose(C, bpy.data.images.load(i.filepath_raw), s.frame_start, 1)
    ec.nouveau(s, "Deux"); W().scene = s
    bpy.ops.nemo_kit.edit()


def corps():
    x, y, w, h = M.vue.ecran(er.mesure().rect(trouve(er.mesure().d, V["e"]))); r = G("NODE_EDITOR", "WINDOW"); u = M.u()
    return r.x + (x + w / 2) * u, r.y + r.height - (y + h * .7) * u
def vise(): V["e"] = er.lis()["edits"][0]["id"]; V["p"] = corps(); V["k"] = M.vue.k; ev(*V["p"])
def molette(k): return [lambda: ev(*V["p"], k, "PRESS"), rien]
def grossit():
    if not M.vue.ouvert: ev(*V["p"], "WHEELUPMOUSE", "PRESS")
def tire(d, v=None): return lambda: ev(V["p"][0] + d, V["p"][1], *(("MIDDLEMOUSE", v) if v else ()))


def c0(): ok("la molette grossit le bac à sable", M.vue.k > V["k"] * 1.1, (V["k"], M.vue.k))
def c1(): q = corps(); ok("le point sous la souris y reste", abs(q[0] - V["p"][0]) < 3 and abs(q[1] - V["p"][1]) < 3, (q, V["p"]))
def avant(): V["x"], V["k"] = M.vue.x, M.vue.k
def c2(): ok("le bouton du milieu promène", abs(M.vue.x - V["x"]) > 20 and M.vue.k == V["k"], (V["x"], M.vue.x))
def c3(): ok("à force de grossir, le montage s'ouvre", M.vue.ouvert == V["e"], (M.vue.ouvert, M.vue.k)); V["pps"] = M.vue.pps
def c4(): ok("dedans, elle grossit le temps", M.vue.ouvert == V["e"] and M.vue.pps > V["pps"] * 1.1, (V["pps"], M.vue.pps))
def c5(): ok("dézoomer referme le montage", M.vue.ouvert is None, M.vue.ouvert)
calme = quand(lambda: M.vue.vise is None, 2)


lance([debut, rien, rien, quand(lambda: M.E["vu"], 2), calme, vise, rien, *molette("WHEELUPMOUSE"), c0, c1,
       avant, tire(0, "PRESS"), rien, tire(40), rien, tire(80), rien, tire(80, "RELEASE"), rien, c2, vise, rien,
       *[q for _ in range(12) for q in (grossit, rien, calme)], c3, *molette("WHEELUPMOUSE"), c4,
       *molette("WHEELDOWNMOUSE") * 9, calme, c5])
