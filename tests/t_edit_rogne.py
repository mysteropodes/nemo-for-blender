"""Les retouches fines d'un montage : rogner et refermer, déplacer une coupe, glisser le contenu, faire coulisser, étirer, figer, extraire, recoller, et cent plans sans attendre"""
import os, struct, sys, time, wave
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import edit_clips as ec, edit_fondu as ef, edit_rogne as rg
C = bpy.context


def film(n, images):
    """Une vidéo de quelques images de couleur, faite par Blender"""
    p, s = os.path.join(OUT, n + ".mp4"), bpy.data.scenes.new("film")
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 64, 36, 100
    s.render.fps, s.frame_start, s.frame_end = 25, 1, images
    s.sequence_editor_create()
    q = s.sequence_editor.strips.new_effect("c", "COLOR", 1, 1, length=images)
    q.color = .2, .4, .8
    s.render.image_settings.media_type = "VIDEO"
    s.render.ffmpeg.format, s.render.ffmpeg.codec, s.render.filepath, s.render.use_file_extension = "MPEG4", "H264", p, False
    bpy.ops.render.render(animation=True, scene=s.name)
    bpy.data.scenes.remove(s)
    return bpy.data.images.load(p)


def vu(*L): return [(L_.a - m().debut, L_.b - m().debut) for L_ in (m().clip(n) for n in L or N)]
def m(): return ec.lis(S)
def refait():
    """Trois plans de 50 images qui se suivent, pris au milieu d'une vidéo de 200, et un son dessous"""
    with ef.geste(C, S):
        ec.ote(C, S, list(m().clips))
    S.pop(ec.VERROUS, None)
    N.clear()
    with ef.geste(C, S):
        for i in range(3):
            k = ec.pose(C, V, S.frame_start, 1)
            rg.T().move_span(k, 50 * i - 60, True)
            ec.sale(S)
            ec.borne(S, m().clip(k.name), S.frame_start + 50 * i, S.frame_start + 50 * i + 49)
            N.append(k.name)
        k = ec.pose(C, SON, S.frame_start + 100, 1)
        N.append(k.name)
def dedans(n):
    """La première image de la vidéo que montre ce plan"""
    c = m().clip(n); return c.a - round(rg.glisse_dedans(c)["ak_start"])
def retouche(n, mode, bord, d):
    r = rg.Rogne(C, S, n, mode, bord); q = r.va(d); r.fin(); return q


compo(64, 36)
S, N = C.scene, []
S[ec.MONTAGE] = 1
V = film("bleu", 200)
q = os.path.join(OUT, "ton.wav")
with wave.open(q, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(struct.pack("<h", 900) * 16000)
SON = bpy.data.sounds.load(q)
refait()
ok("départ : trois plans et un son", vu() == [(0, 49), (50, 99), (100, 149), (100, 149)] and [dedans(n) for n in N[:3]] == [60] * 3, (vu(), [dedans(n) for n in N[:3]]))
retouche(N[0], rg.SUITE, 1, 10)
ok("rallonger la fin pousse toute la suite", vu() == [(0, 59), (60, 109), (110, 159), (110, 159)] and dedans(N[1]) == 60, vu())
refait(); retouche(N[1], rg.SUITE, -1, 20)
ok("rogner le début referme le trou", vu() == [(0, 49), (50, 79), (80, 129), (80, 129)] and dedans(N[1]) == 80, (vu(), dedans(N[1])))
refait(); r = rg.Rogne(C, S, N[0], rg.SUITE, 1); r.va(-20); x = vu(); r.renonce()
ok("pendant le geste la suite se montre déjà, et Échap remet tout", x == [(0, 29), (30, 79), (80, 129), (80, 129)] and vu() == [(0, 49), (50, 99), (100, 149), (100, 149)], (x, vu()))
ec.verrouille(S, "A1"); retouche(N[0], rg.SUITE, 1, -20)
ok("une piste verrouillée ne suit pas", vu()[2:] == [(80, 129), (100, 149)], vu())
refait(); a = retouche(N[1], rg.COUPE, -1, 15)
ok("déplacer la coupe : l'un gagne ce que l'autre perd", a == 15 and vu()[:3] == [(0, 64), (65, 99), (100, 149)] and dedans(N[1]) == 75, (a, vu(), dedans(N[1])))
refait(); a = retouche(N[1], rg.COUPE, -1, 500); b = vu()[:2]; refait(); c = retouche(N[1], rg.COUPE, -1, -500)
ok("sans jamais avaler un plan entier", a == 49 and b == [(0, 98), (99, 99)] and c == -49, (a, b, c))
refait(); retouche(N[1], rg.DEDANS, 0, 25); b = dedans(N[1]); a = retouche(N[1], rg.DEDANS, 0, 500)
ok("glisser le contenu ne bouge pas le plan, et s'arrête au début de la vidéo", vu()[1] == (50, 99) and b == 35 and dedans(N[1]) == 0 and a == 35, (vu(), b, a, dedans(N[1])))
refait(); retouche(N[1], rg.ENTRE, 0, 12)
ok("faire coulisser : les voisins s'ajustent", vu()[:3] == [(0, 61), (62, 111), (112, 149)] and dedans(N[1]) == 60 and dedans(N[2]) == 72, (vu(), dedans(N[2])))
refait(); retouche(N[2], rg.VITESSE, 1, 50); k = rg.glisse_dedans(m().clip(N[2]))
ok("étirer change la vitesse : même contenu, deux fois plus long", vu()[2] == (100, 199) and abs(k["ak_stretch"] - 200) < .01 and round((m().clip(N[2]).a - k["ak_start"]) / 2) == 60, (vu(), k["ak_stretch"], k["ak_start"]))
refait(); f = rg.bout(C, S, N[1], S.frame_start + 60, -1)
ok("rogner le début à la tête de lecture", f == S.frame_start + 50 and vu()[1:3] == [(50, 89), (90, 139)] and dedans(N[1]) == 70, (f, vu()))
refait(); f = rg.bout(C, S, N[1], S.frame_start + 60, 1)
ok("rogner la fin à la tête de lecture", f == S.frame_start + 60 and vu()[1:3] == [(50, 59), (60, 109)], (f, vu()))
refait(); rg.extrait(C, S, S.frame_start + 30, S.frame_start + 69, True); L = sorted((c.a - m().debut, c.b - m().debut, c.son) for c in m().clips)
ok("extraire un passage et refermer", L == [(0, 29, False), (30, 59, False), (60, 109, False), (60, 109, True)], L)
refait(); rg.extrait(C, S, S.frame_start + 60, S.frame_start + 69, False); L = sorted((c.a - m().debut, c.b - m().debut) for c in m().clips if not c.son); n = rg.referme(C, S, False, 1); L2 = sorted((c.a - m().debut, c.b - m().debut) for c in m().clips if not c.son)
ok("enlever sans refermer, puis refermer le vide", L == [(0, 49), (50, 59), (70, 99), (100, 149)] and n == 1 and L2 == [(0, 49), (50, 59), (60, 89), (90, 139)], (L, n, L2))
refait(); rg.groupe(C, S, N[1:3], 100); x = vu(); rg.groupe(C, S, N[1:3], -100, 1); p = [c.piste for c in (m().clip(n) for n in N[1:3])]
ok("plusieurs plans se déplacent ensemble, et changent de piste", x[1:3] == [(150, 199), (200, 249)] and vu()[1:3] == [(50, 99), (100, 149)] and p == [2, 2], (x, vu(), p))
refait(); n = rg.fige(C, S, N[1], S.frame_start + 70); c = m().clip(n)
ok("figer l'image : la suite du plan s'arrête dessus", (c.a - m().debut, c.b - m().debut) == (70, 99) and "ak_remap" in rg.remap.film(c.k) and "ak_remap" not in rg.remap.film(m().clip(N[1]).k), vu())
refait()
with ef.geste(C, S): ec.scinde(C, S, m().clip(N[1]), S.frame_start + 70)
a = len(m().clips); r = rg.recolle(C, S, N[1])
ok("recoller deux morceaux qui se suivent", a == 5 and r and len(m().clips) == 4 and vu()[1] == (50, 99) and not rg.recolle(C, S, N[1]), (a, r, vu()))
refait()
with ef.geste(C, S): ef.note(m().clip(N[1]).k, "fondu", .4)
retouche(N[0], rg.SUITE, 1, 10); c = m().clip(N[1])
ok("une transition reste sur sa coupe", c.passage and c.a - m().debut == 60 and vu()[0] == (0, 59), (vu(), c.passage))
refait()
with ef.geste(C, S):
    for i in range(97): ec.pose(C, bpy.data.images.load(os.path.join(OUT, "bleu.mp4"), check_existing=True), S.frame_start + 200 + i * 200, 1)
t = time.monotonic(); r = rg.Rogne(C, S, N[0], rg.SUITE, 1); t1 = time.monotonic(); [r.va(d) for d in range(-20, 0)]; t2 = time.monotonic(); r.fin(); t3 = time.monotonic()
print(f"MESURE cent plans : prendre {t1 - t:.2f} s, un pas {(t2 - t1) / 20 * 1000:.0f} ms, lâcher {t3 - t2:.2f} s")
ok("cent plans : un pas de la souris reste sous 60 ms", (t2 - t1) / 20 < .06, (t2 - t1) / 20)
print("FIN"); sys.stdout.flush(); os._exit(0)
