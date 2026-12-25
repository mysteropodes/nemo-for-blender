"""Cadences 23,976, 29,97, 59,94 : timecode, clés en secondes, vidéo, son, export ; timecode de départ ; la caméra 3D ne revient pas"""
import json, os, shutil, subprocess, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import bench, comp, comps, exprs, headers, remap, renders, sound, tc, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T(); S0 = os.environ["S"]; D = os.path.join(OUT, "cadences"); shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
FF = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"; reg = lambda **k: A.comp_settings(**{**dict(preset="CUSTOM", width=320, height=180, fps=25, seconds=4, color=(0, 0, 0), mode="2D"), **k})
def flux(p): return json.loads(subprocess.run([FF, "-v", "error", "-count_packets", "-show_streams", "-of", "json", p], capture_output=True, text=True).stdout)["streams"]
def essai(f):
    try: compo(320, 180); [setattr(sc, k, v) for k, v in (("ak_tc_start", 0), ("ak_tc_drop", False), ("ak_frames", False))]; f()
    except Exception: print("RESULTAT ECHEC", f.__name__); traceback.print_exc()
def cadence():
    for v, n in ((23.976, 24), (29.97, 30), (59.94, 60)):
        reg(fps=v, seconds=10); f = bench.fps(sc); ok(f"cadence {v}", sc.render.fps == n and abs(f - n * 1000 / 1001) < 1e-4 and sc.frame_end == round(10 * f) - 1, (f, sc.frame_end))
    reg(fps=25, seconds=10); ok("25 reste 25", (sc.render.fps, sc.render.fps_base, sc.frame_end) == (25, 1.0, 249))
def timecode():
    t = lambda f: tc.show(sc, sc.frame_start + f); reg(fps=29.97, drop="DROP"); V = {0: "0;00;00;00", 1799: "0;00;59;29", 1800: "0;01;00;02", 17981: "0;09;59;29", 17982: "0;10;00;00", 107892: "1;00;00;00"}; ok("29,97 drop frame", all(t(f) == x for f, x in V.items()), {f: t(f) for f in V}); ok("aller et retour, 3 heures", all(tc.parse(sc, tc.text(sc, f)) == f for f in range(0, 330000, 37)))
    reg(fps=29.97, drop="NON"); ok("29,97 sans perte", t(1800) == "0:01:00:00" and t(107892) == "0:59:56:12", (t(1800), t(107892))); reg(fps=59.94); ok("59,94 : quatre numeros sautes", t(3600) == "0;01;00;04" and t(215784) == "1;00;00;00", (t(3600), t(215784))); reg(fps=23.976); ok("23,976", t(24) == "0:00:01:00" and t(86400) == "1:00:00:00", t(24)); reg(fps=25); ok("25 comme avant", t(60) == "0:00:02:10")
def depart():
    reg(fps=25, seconds=10, start="1:00:00:00"); sc.frame_set(60); ok("timecode de depart", sc.ak_timecode == "1:00:02:10" and sc.frame_start == 0, sc.ak_timecode); sc.ak_timecode = "1:00:03:00"; ok("aller a un temps tape", sc.frame_current == 75, sc.frame_current); sc.ak_timecode = "+5"; ok("+5", sc.frame_current == 80); sc.ak_frames = True; ok("en images aussi", sc.ak_timecode == "90080", sc.ak_timecode); sc.ak_timecode = "90010"; ok("en images, tape", sc.frame_current == 10, sc.frame_current); sc.ak_frames = False
    ok("lu par les expressions", exprs._comp(sc.name, "displayStartTime") == 3600, exprs._comp(sc.name, "displayStartTime")); reg(fps=50, seconds=10); ok("le depart suit la cadence", tc.show(sc, 0) == "1:00:00:00", tc.show(sc, 0)); reg(fps=50, start="n'importe"); ok("depart illisible : garde l'ancien", tc.show(sc, 0) == "1:00:00:00")
def cles():
    reg(fps=30, seconds=4); A.add_layer(kind="RECT", color=(1, 0, 0)); o = C.object; o.scale = (.2, .2, 1)
    for f, x in ((0, -1), (60, 1)): o.location.x = x; o.keyframe_insert("location", index=0, frame=f)
    T.give_span(o, sc); T.set_span(o, 30, 89); X = lambda: [round(k.co.x, 2) for k in T.curves_for(o, "location")[0].keyframe_points]
    reg(fps=60, seconds=4); ok("30 vers 60 : cles et barre en secondes", X() == [0, 120] and T.span_of(o, sc) == (60, 179) and sc.frame_end == 239, (X(), T.span_of(o, sc))); reg(fps=59.94, seconds=4); ok("60 vers 59,94 : memes images", X() == [0, 120] and T.span_of(o, sc) == (60, 179), (X(), T.span_of(o, sc))); reg(fps=29.97, seconds=4); ok("59,94 vers 29,97", X() == [0, 60] and T.span_of(o, sc) == (30, 89), (X(), T.span_of(o, sc)))
    g = bpy.data.grease_pencils.new("G"); y = g.layers.new("l"); [y.frames.new(f) for f in (0, 1, 10, 25)]; q = bpy.data.objects.new("D", g); sc.collection.objects.link(q); reg(fps=59.94, seconds=4); a = [f.frame_number for f in y.frames]; reg(fps=14.985, seconds=4); ok("les dessins 2D aussi", a == [0, 2, 20, 50] and [f.frame_number for f in y.frames] == [0, 5, 12], (a, [f.frame_number for f in y.frames]))
def media():
    from bl_ext.user_default.nemo_kit.footage import add_image, add_sound
    reg(fps=29.97, seconds=2); p = S0 + "/ech/ntsc.mp4"; sc.frame_set(0); add_image(C, p); v = C.object; n = int(next(s for s in flux(p) if s["codec_type"] == "video")["nb_read_packets"]); a, b = T.span_of(v, sc); L = [round(remap.now(v, sc, f) * 30000 / 1001, 2) for f in (0, 7, 29)]; ok("video 29,97 dans une compo 29,97 : image pour image", b - a + 1 == n and L == [0, 7, 29], (n, b - a + 1, L))
    add_sound(C, S0 + "/snd/bip.wav"); q = [s for s in sc.sequence_editor.strips_all if s.type == "SOUND" and "bip" in s.sound.filepath][-1]; r = q.content_duration; ok("duree du son", abs(r / bench.fps(sc) - float(subprocess.run([FF, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", S0 + "/snd/bip.wav"], capture_output=True, text=True).stdout)) < .05, (r, r / bench.fps(sc)))
def export():
    A.add_layer(kind="RECT")
    for v, x in ((23.976, "24000/1001"), (29.97, "30000/1001"), (59.94, "60000/1001")):
        reg(fps=v, seconds=.5)
        for k, e in (("MP4", ".mp4"), ("PRORES", ".mov"), ("WEBM", ".webm")):
            A.export(filepath=f"{D}/f{v}", kind=k); q = next(s for s in flux(f"{D}/f{v}{e}") if s["codec_type"] == "video"); t = float(q.get("duration") or 0) or None; ok(f"export {v} {k}", (q["r_frame_rate"] == x or k == "WEBM" and abs(eval(q["r_frame_rate"]) - v) < .01) and int(q["nb_read_packets"]) == sc.frame_end + 1 and (t is None or abs(t - (sc.frame_end + 1) / v) < .01), (q["r_frame_rate"], q["nb_read_packets"], t))
def camera():
    reg(mode="3D"); c = comp.comp_camera(sc); z = c.location.z; c.location = (1, 2, 9); c.rotation_euler = (.2, .1, 0); c.data.lens = 35; reg(mode="3D", fps=30, color=(1, 0, 0)); ok("camera 3D deplacee : elle reste", tuple(round(v, 3) for v in c.location) == (1, 2, 9) and round(c.data.lens) == 35, tuple(c.location)); reg(mode="3D", width=640, height=360); ok("meme quand la taille change", tuple(round(v, 3) for v in c.location) == (1, 2, 9))
    d = bpy.data.objects.new("Autre", bpy.data.cameras.new("Autre")); sc.collection.objects.link(d); sc.camera = d; reg(mode="3D", fps=24); ok("une autre camera choisie reste choisie", sc.camera == d and tuple(round(v, 3) for v in c.location) == (1, 2, 9), sc.camera.name)
    compo(320, 180); reg(mode="3D"); c = comp.comp_camera(sc); a = c.location.z; reg(mode="3D", width=640, height=360); ok("camera jamais touchee : elle recadre", abs(c.location.z - 2 * a) < 1e-4, (a, c.location.z)); reg(mode="2D"); c = comp.comp_camera(sc); ok("retour en 2D", c.data.type == "ORTHO" and sc.camera == c)
def lot():
    w = C.window_manager.ak_comps; w.use_fps, w.fps = True, 29.97; [setattr(w, k, False) for k in ("use_size", "use_time", "use_color")]; reg(fps=25); A.comps(do="SET"); ok("panneau Compos : 29,97 aussi", (sc.render.fps, round(sc.render.fps_base, 4)) == (30, 1.001), (sc.render.fps, sc.render.fps_base))
for f in (cadence, timecode, depart, cles, media, export, camera, lot): essai(f)
def colonne_duree():
    from bl_ext.user_default.nemo_kit import columns, headers
    sc.ak_tc_start = 90000; A.add_layer(kind="RECT", color=(1, 0, 0)); o = C.object; r = (sc.frame_start, sc.frame_start + 49); f = round(sc.render.fps / sc.render.fps_base)
    ok("duree : sans le timecode de depart", columns.value(sc, "DUR", o, r).startswith("0:00:0"), columns.value(sc, "DUR", o, r)); ok("entree : avec le timecode de depart", not columns.value(sc, "IN", o, r).startswith("0:00:00:00"), columns.value(sc, "IN", o, r))
    ok("duree tapee : 50 images", tc.read_time(sc, columns.value(sc, "DUR", o, r), 0, True) == 50); ok("entree tapee : premiere image", tc.read_time(sc, columns.value(sc, "IN", o, r), 0) == 0); sc.ak_tc_start = 0
essai(colonne_duree)
