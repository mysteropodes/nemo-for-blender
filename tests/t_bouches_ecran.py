"""La synchro labiale, à la souris : ranger les bouches d'un clic, proposer d'après la voix, corriger, Cmd+Z, écouter. AK_VOIX : un fichier de voix, sinon une voix fabriquée."""
import os, sys, math, wave; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ecran import *
import numpy as np
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_voix.py"), encoding="utf-8").read(); exec(src.split("def ok(")[0]); exec("R = 22050; rng = np.random.default_rng(3)\n" + src.split("rng = np.random.default_rng(3)\n")[1].split("\nfor qui")[0])
from bl_ext.user_default.nemo_kit import anim2d, bouches as B, bucket, paint, panes, peek, planche, planche_vue, sound
D = lambda: O("Bouches"); K = lambda: anim2d.keys(D()); VOIX = os.environ.get("AK_VOIX") or OUT + "/voix.wav"
if not os.environ.get("AK_VOIX"):
    x = np.concatenate([vide(.4) if k == "CLOSED" else voyelle(SON[k], .4, 120) for k in ("CLOSED", "WIDE", "ROUND", "SMALL", "OO", "CLOSED")])
    with wave.open(VOIX, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes((x * 32000).astype(np.int16).tobytes())
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
def trait_(o, f, P, r=.05, mat=0):
    lay = o.data.layers[0]; q = next((q for q in lay.frames if q.frame_number == f), None) or lay.frames.new(f); dr = q.drawing; dr.add_strokes([len(P)]); s = dr.strokes[-1]; s.material_index = mat; s.cyclic = True
    for p, v in zip(s.points, P): p.position, p.radius, p.opacity = (*v, 0), r, 1
    dr.tag_positions_changed()
rond = lambda cx, cy, rx, ry, n=28: [(cx + rx * math.cos(i / n * 2 * math.pi), cy + ry * math.sin(i / n * 2 * math.pi)) for i in range(n)]
def dessine():
    c = bpy.context
    with vue():
        o = paint.new_layer(c, "Visage"); trait_(o, 0, rond(0, .3, 2.3, 2.7, 48), .07); [trait_(o, 0, rond(x, 1.1, .2, .34), .06) for x in (-.8, .8)]; anim2d.touch(o)
        o = paint.new_layer(c, "Bouches"); [o.data.layers[0].frames.remove(q) for q in [q.frame_number for q in o.data.layers[0].frames]]
        for i, (rx, ry) in enumerate(((.7, .03), (.8, .16), (.6, .3), (.75, .7), (.4, .45), (.24, .24))): trait_(o, i, rond(0, -.9, rx, ry))
        anim2d.touch(o); sound.new(c, VOIX)["ak_start"] = 0.0; c.view_layer.objects.active = o; [q.select_set(q == o) for q in S().objects]; S().frame_set(0); S().ak_onion = False; anim2d.sync(); bpy.ops.ed.undo_push(message="pret")
def tete(): r, q = volet(); u = 20 * bpy.context.preferences.system.ui_scale; return r, r.x + q[1] + 3 * u, r.y + q[4] - .6 * u
def ouvre(): clic(*tete()[1:])
def volet():
    r = next(r for a in bpy.context.screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI" and any(q[0].startswith("AK_PT_bouches") for q in peek.panels(r))); return r, next(q for q in peek.panels(r) if q[0].startswith("AK_PT_bouches"))
def place(role=None):
    """Le bouton d'une bouche, ou « Proposer »"""
    r, q = volet(); u = 20 * bpy.context.preferences.system.ui_scale; bas = r.y + q[2] + .5 * u
    if role is None: return r.x + (q[1] + q[3]) / 2, bas + .65 * u
    i = [k for k, _n, _s in B.ROLES].index(role); tall = (r.width / u - 2.2) / 4; y = bas + (1.3 + .25 + 2 + .25 + .5 + .5) * u + (0 if i > 3 else (tall + 1) * u); return r.x + q[1] + .5 * u + (i % 4 + .5) / 4 * (q[3] - q[1] - u), y
montre = lambda role=None: amene(lambda: (volet()[0], *place(role)))      # la place est relue à chaque cran
range_ = lambda k, f: [lambda: S().frame_set(f), rien, montre(k), rien, geste(lambda: [lambda: ev(*place(k))]), rien, geste(lambda: presse(*place(k))), *[rien] * 5]
SIX = ("CLOSED", "TEETH", "SMALL", "WIDE", "ROUND", "OO"); etat = {}
def pose(): p, etat["place"] = etat.get("place"), place("OO"); return p == etat["place"]      # le volet a fini de grandir
def note(k): return lambda: etat.update({k: dict(K())})
jeu = []
bpy.app.handlers.frame_change_post.append(lambda s, _d=None: jeu.append(s.frame_current))
def tourne():
    """Elle joue, et les images posées avancent. La compo dure dix secondes et boucle : ne regarder que l'image du moment tombait parfois pile sur 0"""
    L = [b - a for a, b in zip(jeu, jeu[1:])]; return bpy.context.screen.is_animation_playing and len(set(jeu)) >= 5 and sum(v > 0 for v in L) > .8 * len(L)
LL = [esc, op("mode2d", on=True), rien, rien, dessine, rien, op("tool", tool="SELECT"), rien, lambda: panes.show(bpy.context, "Planche", "R"), *[rien] * 5, lambda: planche_vue.AK_PT_planche, amene(tete), rien, rien, geste(lambda: [ouvre]) , *[rien] * 8, shot("vide"), *[rien] * 4, shot("vide"),
 *[q for i, k in enumerate(SIX) for q in range_(k, i)], lambda: ok("un clic range chaque bouche dans sa case", {k: c.frames for k, c in B.table(D()).items()} == {k: [i] for i, k in enumerate(SIX)}, {k: c.frames for k, c in B.table(D()).items()}), *[rien] * 6, shot("cases"), *[rien] * 4, shot("cases"),
 note("avant"), montre(), rien, geste(lambda: [lambda: ev(*place())]), rien, geste(lambda: presse(*place())), *[rien] * 10, lambda: ok("un clic propose une suite", len(K()) >= 5 and K() != etat["avant"], K()), note("suite"), *[rien] * 5, lambda: S().frame_set(12), *[rien] * 4, shot("suite"), *[rien] * 4, shot("suite"),
 quand(pose, 5, 60), montre("OO"), rien, quand(pose, 3, 30), geste(lambda: [lambda: ev(*place("OO"))]), rien, geste(lambda: presse(*place("OO"))), *[rien] * 6, quand(lambda: 12 in B.table(D())["OO"].frames, 1, 60), lambda: ok("une bouche corrigée d'un clic", 12 in B.table(D())["OO"].frames, B.table(D())["OO"].frames), lambda: touche("Z", oskey=True), *[rien] * 5, lambda: ok("Cmd+Z rend la proposition", K() == etat["suite"], K()),
 lambda: S().frame_set(0), rien, jeu.clear, lambda: touche("SPACE"), *[rien] * 12, lambda: ok("la lecture tourne", tourne(), jeu[-12:]), lambda: touche("SPACE"), *[rien] * 4, lambda: ok("Espace l'arrête", not bpy.context.screen.is_animation_playing), shot("fin")]
deroule(LL, .1)
