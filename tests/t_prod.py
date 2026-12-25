"""Préréglages, son converti en clés, file de rendu. PARTIE presets|son|file"""
GARDE = "Force"
import sys, os, traceback, wave, json, shutil; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import presets, sound_keys, renders, fx, fx_pile, exprs, expr_commandes, units, sound, scripts, langue
C = bpy.context; T = units.T; OPA, ROT = units.OPA, units.ROT; ops = bpy.ops.nemo_kit; part = os.environ.get("PARTIE", "")
def essai(nom):
    def d(f):
        if part and part != nom: return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d
def calque(kind="RECT", nom="A"): ops.add_layer("EXEC_DEFAULT", kind=kind); o = C.object; o.name = nom; return o
def a(o, p, f, i=0): return next(c for c in T().curves_for(o, p) if c.array_index == i).evaluate(f)
@essai("presets")
def _():
    compo(480, 270); d0 = presets.folder(); D = os.path.join(OUT, "pre"); shutil.rmtree(D, ignore_errors=True); os.makedirs(D); presets.folder = lambda: D
    o = calque("ELLIPSE"); o.scale = (.3, .3, 1); o.location = (1, .5, 0); f0 = sc.frame_current
    i = fx.add(C, o, "stroke"); q = fx.FX["stroke"][3]; fx.set_param(o, i, next(x for x in q if x[0] == "ep") if any(x[0] == "ep" for x in q) else q[1], 7)
    ks = [x[0] for x in q]
    for f, x in ((5, -1), (15, 1)): o.location.x = x; o.keyframe_insert("location", index=0, frame=f)
    fc = T().curves_for(o, "location")[0]
    for k in fc.keyframe_points: k.interpolation = "BEZIER"; k.handle_left_type = k.handle_right_type = "FREE"
    fc.keyframe_points[0].handle_right = (9, -1); fc.keyframe_points[1].handle_left = (7, 1); fc.update()
    expr_commandes.put(o, ROT, "time*90"); j = fx.add(C, o, "slider"); fx.rename(o, j, "Force"); expr_commandes.put(o, "scale", 'effect("Force")("Curseur") > -1 ? value : value*2')
    ops.preset_save(name="Mon/essai", rest="LAST"); ok("enregistré, nom nettoyé", presets.mine() == ["Mon-essai"], presets.mine()); ops.preset_save(name="Mon/essai"); ok("jamais d'écrasement", presets.mine() == ["Mon-essai", "Mon-essai 2"], presets.mine())
    b = calque("RECT", "B"); fx.add(C, b, "blur"); b.location = (-1, -.5, 0); b.scale = (.3, .3, 1); sc.frame_set(20); T().pick(C, [b]); ops.preset_apply(name="Mon-essai")
    ok("effets posés à la suite", [k for _n, k, _o in fx.stack(b)] == ["blur", "stroke", "slider"], fx.stack(b)); ok("réglage gardé", b[fx.prop(2, ks[1])] == o[fx.prop(1, ks[1])] or abs(b[fx.prop(2, "ep")] - 7) < 1e-4 if "ep" in ks else b[fx.prop(2, ks[1])] == o[fx.prop(1, ks[1])])
    ok("position relative au calque", abs(a(b, "location", 30) + 1) < 1e-4 and abs(a(b, "location", 20) + 3) < 1e-4, (a(b, "location", 20), a(b, "location", 30))); ok("même courbe", all(abs(a(b, "location", 15 + f) + 2 - a(o, "location", f)) < 1e-3 for f in range(5, 16)), [round(a(b, "location", 15 + f) + 2 - a(o, "location", f), 3) for f in range(5, 16)])
    ok("expressions reprises", {p for p in exprs.recs(b)} == {ROT, "scale"} and not any(r.get("err") for r in exprs.recs(b).values()), exprs.recs(b))
    sc.frame_set(0); n = 0
    for g, S in presets._shelf().items():
        for m in S:
            c = calque("RECT", f"{g} {m}"); c.location = (.4, .2, 0); c.scale = (.2, .2, 1); T().pick(C, [c]); r = ops.preset_apply(name=m, group=g); n += r == {"FINISHED"}; end = max([k.co.x for x in T().curves_of(c) for k in x.keyframe_points] or [0])
            if g == "Entrées" and (abs(T().curves_for(c, "location")[0].evaluate(end) - (.4 if T().curves_for(c, "location")[0].array_index == 0 else .2)) > 1e-4 if T().curves_for(c, "location") else abs(c.location.x - .4) > 1e-5): ok("arrive à sa place : " + m, False)
            if any(x.get("err") for x in exprs.recs(c).values()): ok("expression juste : " + m, False, exprs.recs(c))
    ok("les préréglages livrés se posent tous", n == sum(len(S) for S in presets._shelf().values()), n)
    for x in list(sc.objects): x.ak_visible = x.name in {"B0", "B1"}
    L = [calque("RECT", f"B{k}") for k in range(2)]
    for k, x in enumerate(L): x.scale = (.15, .15, 1); x.location = (0, .6 - 1.2 * k, 0)
    sc.frame_set(0); T().pick(C, L); C.window_manager.ak_pre_step = 6; ops.preset_apply(name="Glisser depuis la gauche", group="Entrées"); s = sorted(min(k.co.x for k in T().curves_for(x, "location")[0].keyframe_points) for x in L); ok("cascade entre calques", s == [0, 6], s); C.window_manager.ak_pre_step = 0; [rendu(f"casc{f}", f) for f in (4, 8, 14)]
    ops.preset_do("EXEC_DEFAULT", do="DELETE", name="Mon-essai 2"); ok("supprimé", presets.mine() == ["Mon-essai"]); presets.folder = lambda: d0
@essai("son")
def _():
    compo(480, 270); p = os.path.join(OUT, "beat.wav"); R = 44100; t = np.arange(2 * R) / R; g = sum(np.where((t >= k) & (t < k + .12), np.sin(2 * np.pi * 60 * t) * np.exp(-(t - k) * 20), 0) for k in (0, .5, 1, 1.5)) * .9; d = np.where((t > .75) & (t < .85), np.sin(2 * np.pi * 6000 * t) * .5, 0)
    with wave.open(p, "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(R); w.writeframes((np.stack((g, d), 1) * 32000).astype("<i2").tobytes())
    sc.frame_set(0); o = sound.new(C, p); r = ops.sound_keys(fall=0, stretch=False); n = C.object; ok("un nul et six curseurs", n.name == "Amplitude audio" and [fx_pile.title(n, i, k) for i, k, _ in fx.stack(n)] == list(sound_keys.SLIDERS), fx.stack(n)); v = lambda name, f: a(n, fx.path(sound_keys.SLIDERS.index(name) + 1, "curseur"), f)
    ok("grosse caisse : graves sur les temps", min(v("Graves", f) for f in (0, 13, 25, 38)) > 8 * max(v("Graves", f) for f in (8, 20, 33, 46)), [round(v("Graves", f), 1) for f in (0, 13, 25, 38, 8, 20)]); ok("cymbale : aigus seulement", v("Aigus", 20) > 10 and v("Graves", 20) < 1 and v("Aigus", 26) < 1, (v("Aigus", 20), v("Graves", 20), v("Aigus", 26))); ok("canaux séparés", v("Canal gauche", 1) > 5 and v("Canal droit", 1) < .5 and v("Canal droit", 20) > 5)
    c = calque("RECT", "C"); c.scale = (.5, .5, 1); T().pick(C, [c]); ops.sound_react(band="Graves", amount=100); m = [exprs.matrix(c, f).to_scale().x for f in (0, 8)]; ok("une forme réagit aux graves", m[0] > m[1] * 1.05, m)
    autre = lambda t: next(iter(langue.ailleurs(t)), t); n.name = autre(sound_keys.NAME); [fx_pile.rename(n, i, autre(fx_pile.title(n, i, k))) for i, k, _ in fx.stack(n)]; nuls = len(sc.objects); e = calque("RECT", "E"); e.scale = (.5, .5, 1); T().pick(C, [e]); ops.sound_react(band="Graves", amount=100); m = [exprs.matrix(e, f).to_scale().x for f in (0, 8)]
    ok("le nul d'un projet fait dans l'autre langue sert encore", n.name != sound_keys.NAME and len(sc.objects) == nuls + 1 and m[0] > m[1] * 1.05, (n.name, len(sc.objects) - nuls, m)); n.name = sound_keys.NAME; [fx_pile.rename(n, i, t) for (i, _k, _on), t in zip(fx.stack(n), sound_keys.SLIDERS)]
    o.select_set(True); T().pick(C, [o]); o["ak_start"] = 10.0; ops.sound_keys(); n = C.object; f5 = a(n, fx.path(4, "curseur"), 5); ok("son décalé, montée jusqu'à 100", f5 == 0 and max(a(n, fx.path(4, "curseur"), f) for f in range(50)) > 99.9, f5)
@essai("file")
def _():
    from bl_ext.user_default.nemo_kit import comp
    D = os.path.join(OUT, "file"); shutil.rmtree(D, ignore_errors=True); os.makedirs(D); compo(160, 90); calque("RECT").scale = (.2, .2, 1); sc.frame_end = 5; s1 = sc; keep = renders._keep(s1)
    q = renders.add(s1, D + "/un", "MP4"); q2 = renders.add(s1, D + "/un", "MP4"); ok("deux sorties, deux noms", (os.path.basename(q.path), os.path.basename(s1.ak_rendus[1].path)) == ("un.mp4", "un 2.mp4"), [x.path for x in s1.ak_rendus])
    s2 = bpy.data.scenes.new("Deux"); C.window.scene = s2; bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=80, height=60, fps=25, seconds=1, color=(1, 0, 0), mode="2D"); s2.frame_end = 4; s2.use_preview_range = True; s2.frame_preview_start, s2.frame_preview_end = 1, 3; renders.add(s2, D + "/deux", "PNG", "WORK"); renders.add(s2, D + "/trois", "PRORES"); s2.ak_rendus[1].on = False; C.window.scene = s1
    ops.queue(do="RUN"); F = sorted(os.listdir(D)); ok("tout est rendu, sauf ce qui est décoché", F == sorted(["un.mp4", "un 2.mp4"] + [f"deux_{k:04d}.png" for k in (1, 2, 3)]), F); etats = {s.name: [q.state for q in s.ak_rendus] for s in bpy.data.scenes}; ok("états", {k: v for k, v in etats.items() if v} == {s1.name: ["DONE", "DONE"], s2.name: ["DONE", "WAIT"]}, etats)
    ok("réglages remis, compo de départ affichée", renders._keep(s1) == keep and C.window.scene == s1 and (s2.frame_start, s2.frame_end) == (0, 4), (s2.frame_start, s2.frame_end)); ok("la film a six images", bpy.data.movieclips.load(D + "/un.mp4").frame_duration == 6)
    ops.queue(do="AGAIN", scene=s1.name, i=0); renders.run(C); ok("relancé : nouveau fichier", os.path.exists(D + "/un 3.mp4"), sorted(os.listdir(D)))
print("FIN")
