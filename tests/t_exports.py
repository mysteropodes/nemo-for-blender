"""Exports : chaque format, relu par ffprobe (codec, profil, cadence, transparence, son), tailles, débit, file de rendu, réglages remis"""
import json, os, shutil, subprocess, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
_ok = ok
def ok(n, c, i=""):                                     # 5.2 sans fenêtre : un seul son par lancement, Blender refuse les suivants (voir t_son_ecran)
    if bpy.app.version < (5, 3, 0) and any(k in n for k in ("son MP3", "son AAC", "la file suit")): print("SAUTE", n)
    else: _ok(n, c, i)
from bl_ext.user_default.nemo_kit import export, exprs, expr_commandes, fx, renders, sound
C, A = bpy.context, bpy.ops.nemo_kit; M = os.environ["S"] + "/snd/"; D = os.path.join(OUT, "exports"); shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
FF = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"; FM = FF.replace("ffprobe", "ffmpeg")
def lire(p):
    j = json.loads(subprocess.run([FF, "-v", "error", "-count_packets", "-show_streams", "-show_format", "-of", "json", p], capture_output=True, text=True).stdout or "{}"); S = j.get("streams", [])
    return next((q for q in S if q["codec_type"] == "video"), {}), next((q for q in S if q["codec_type"] == "audio"), {}), j.get("format", {})
def alpha(p, x, y, w):
    b = subprocess.run([FM, "-v", "error", *(["-c:v", "libvpx-vp9"] if p.endswith("webm") else []), "-i", p, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True).stdout; i = (y * w + x) * 4
    return tuple(b[i:i + 4])
def bruit(o):
    return o
compo(320, 180); sc.render.fps = 25; sc.render.fps_base = 1.0; sc.frame_end = 14; PART = os.environ.get("PARTIE") or "films,reste"        # par morceaux : d'un bloc, une demi-heure sans carte graphique
if os.environ.get("CI"): sc.eevee.taa_render_samples = 8
A.add_layer(kind="RECT", color=(1, .5, 0)); o = C.object; o.scale = (.3, .3, 1)
from bl_ext.user_default.nemo_kit.footage import add_sound
add_sound(C, M + "bip.wav")
garde = renders._keep(sc)
def sortir(nom, kind, **k): r = A.export(filepath=f"{D}/{nom}", kind=kind, **k); return r
def film(nom, kind, fin, codec, profil, son, pix, fond, **k):
    try:
        r = sortir(nom, kind, **k); p = f"{D}/{nom}{fin}"; v, a, f = lire(p); a0, a1 = alpha(p, 4, 4, int(v["width"])), alpha(p, int(v["width"]) // 2, int(v["height"]) // 2, int(v["width"]))
        ok(nom, r == {"FINISHED"} and v["codec_name"] == codec and (profil is None or profil in v.get("profile", "")) and a.get("codec_name") == son and v["r_frame_rate"] == "25/1" and v["nb_read_packets"] == "15" and (pix in v["pix_fmt"] or v.get("tags", {}).get("alpha_mode") == pix), (v["codec_name"], v.get("profile"), v["pix_fmt"], v["codec_tag_string"], v["r_frame_rate"], v["nb_read_packets"], a.get("codec_name"), v.get("tags", {}).get("alpha_mode")))
        ok(nom + (" : fond opaque" if fond else " : fond transparent"), (a0[3] == 255) == fond and a1[3] > 250 and a1[0] > 200, (a0, a1))
        return v, a, f
    except Exception: print("RESULTAT ECHEC", nom); traceback.print_exc(); return {}, {}, {}
if "films" in PART:
    film("h264", "MP4", ".mp4", "h264", None, "aac", "yuv420p", True)
    v, _a, _f = film("h265", "H265", ".mp4", "hevc", None, "aac", "yuv420p", True); ok("h265 lisible par QuickTime", v.get("codec_tag_string") == "hvc1", v.get("codec_tag_string"))
    for p, n, pix in (("422_PROXY", "Proxy", "422"), ("422_LT", "LT", "422"), ("422_STD", "Stan" + "dard", "422"), ("422_HQ", "HQ", "422"), ("4444", "4444", "yuva444")): film("prores_" + p, "PRORES", ".mov", "prores", n, "pcm_s16le", pix, p != "4444", profile=p)
    film("webm", "WEBM", ".webm", "vp9", None, "opus", "1", False)
ok("les reglages de la compo reviennent", renders._keep(sc) == garde and not renders._now, [(a, b) for a, b in zip(renders._keep(sc)["ffmpeg"], garde["ffmpeg"]) if a != b])
def sons():
    for c, e, n in (("WAV", ".wav", "pcm_s16le"), ("MP3", ".mp3", "mp3"), ("AAC", ".aac", "aac")):
        sortir("son", "SOUND", codec=c); _v, a, f = lire(D + "/son" + e); t = float(a.get("duration") or f.get("duration", 0)); ok("son " + c, a.get("codec_name") == n and a["sample_rate"] == "48000" and abs(t - .6) < .08 and not _v, (a.get("codec_name"), t))
    raw = subprocess.run([FM, "-v", "error", "-i", D + "/son.wav", "-f", "s16le", "-ac", "1", "-"], capture_output=True).stdout; ok("le son n'est pas muet", max(raw) > 0 and any(raw))
def png():
    sortir("suite", "PNG"); L = sorted(f for f in os.listdir(D) if f.startswith("suite_")); v, _a, _f = lire(D + "/" + L[0]); ok("suite PNG", len(L) == 15 and v["codec_name"] == "png" and v["pix_fmt"] == "rgba", (len(L), v["pix_fmt"]))
def tailles():
    for k, w, t in (("50", 0, (160, 90)), ("200", 0, (640, 360)), ("CUSTOM", 214, (214, 120))):
        sortir("t" + k, "MP4", size=k, **({"width": w} if w else {})); v, _a, _f = lire(f"{D}/t{k}.mp4"); ok("taille " + k, (v["width"], v["height"]) == t, (v["width"], v["height"]))
    ok("la compo garde sa taille", (sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage) == (320, 180, 100) and "ak_taille" not in sc)
def fidele():
    expr_commandes.put(o, "location", "[thisComp.width / 4, thisComp.height / 2]"); A.add_layer(kind="ADJUST"); q = C.object; fx.add(C, q, "blur"); i = fx.stack(q)[-1][0]; q[fx.prop(i, "rayon")] = 20.0; fx.rebuild(q); C.view_layer.update()
    n = sum(len(t.nodes) for t in export._trees(sc.compositing_node_group, set())); sortir("grand", "PNG", size="100"); sortir("petit", "PNG", size="50"); G = lambda p: (lambda i: (list(i.pixels), i.size[0]))(bpy.data.images.load(p, check_existing=False)); (a, w), (b, z) = G(D + "/grand_0005.png"), G(D + "/petit_0005.png")
    L = [abs(sum(a[((2 * y + d) * w + 2 * x + e) * 4 + 3] for d in (0, 1) for e in (0, 1)) / 4 - b[(y * z + x) * 4 + 3]) for x in range(2, 158, 3) for y in range(2, 88, 3)]; ok("a 50 % : meme image, flou et expression compris", max(L) < .06 and max(b[3::4]) > .3, (round(max(L), 3), round(max(b[3::4]), 2))); ok("les noeuds de la compo reviennent", sum(len(t.nodes) for t in export._trees(sc.compositing_node_group, set())) == n)
    exprs.remove(o, "location"); bpy.data.objects.remove(q)
def debit():
    im = bpy.data.images.new("b", 320, 180); import random; random.seed(1); im.pixels = [random.random() for _ in range(320 * 180 * 4)]; im.filepath_raw = D + "/bruit.png"; im.file_format = "PNG"; im.save(); A.import_footage(filepath=D + "/bruit.png"); z = C.object
    for i in range(3): z.scale[0] = 1 + i / 10; z.keyframe_insert("scale", index=0, frame=i * 7)
    sc.frame_end = 74; R = {}; lisse = sc.eevee.taa_render_samples; sc.eevee.taa_render_samples = 1        # 300 images : une demi-heure sans carte graphique, et le poids ne dépend pas du lissage
    for k, q in (("haute", {"quality": "HIGH"}), ("basse", {"quality": "LOW"}), ("d1", {"quality": "RATE", "rate": .2}), ("d4", {"quality": "RATE", "rate": .5})): sortir(k, "MP4", **q); R[k] = os.path.getsize(f"{D}/{k}.mp4") * 8 / 3 / 1e6
    ok("la qualite change le poids", R["haute"] > R["basse"] * 1.5, R); ok("le debit demande est tenu", .12 < R["d1"] < .34 and .3 < R["d4"] < .7, R); bpy.data.objects.remove(z); sc.frame_end = 14; sc.eevee.taa_render_samples = lisse
def zone():
    sc.use_preview_range = True; sc.frame_preview_start, sc.frame_preview_end = 3, 7; sortir("zone", "MP4", span="WORK"); v, _a, _f = lire(D + "/zone.mp4"); ok("export de la zone de travail", v["nb_read_packets"] == "5" and (sc.frame_start, sc.frame_end) == (0, 14), v["nb_read_packets"]); sc.use_preview_range = False
def file():
    q = renders.add(sc, D + "/file", "PRORES"); q.profile = "422_HQ"; q.size = "50"; q = renders.add(sc, D + "/file", "SOUND"); ok("un nouvel element reprend les choix du precedent", q.profile == "422_HQ" and q.size == "50"); q.codec = "MP3"; q = renders.add(sc, D + "/file", "WEBM"); q.size = "100"; g = renders._keep(sc)
    A.queue(do="RUN"); v, _a, _f = lire(D + "/file.mov"); w, _b, _g = lire(D + "/file.webm"); _v, b, _g = lire(D + "/file.mp3"); ok("la file suit les memes choix", [x.state for x in sc.ak_rendus] == ["DONE"] * 3 and v["profile"] == "HQ" and v["width"] == 160 and w["codec_name"] == "vp9" and w["width"] == 320 and b["codec_name"] == "mp3", ([x.state for x in sc.ak_rendus], v.get("profile"), v.get("width"), sorted(f for f in os.listdir(D) if f.startswith("file")))); ok("reglages remis apres la file", renders._keep(sc) == g)
def vide():
    for s in list(sc.sequence_editor.strips): sc.sequence_editor.strips.remove(s)
    ok("sans son : dit, rien d'ecrit", sortir("rien", "SOUND") == {"CANCELLED"} and not os.path.exists(D + "/rien.wav"))
for f in (sons, png, tailles, fidele, zone, file, debit, vide) if "reste" in PART else ():
    try: f()
    except Exception: print("RESULTAT ECHEC", f.__name__); traceback.print_exc()
