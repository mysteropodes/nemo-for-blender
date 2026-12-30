"""Nettoyer un son : ce qu'on gagne en bruit, ce que devient la voix, le niveau, la longueur ; puis sur un calque : le nouveau son, le retour en arrière, un média remplacé, un projet déplacé, et le projet enregistré lu tel quel"""
import os, sys, wave; sys.path.insert(0, os.path.dirname(__file__))
import bpy, numpy as np
from bl_ext.user_default.nemo_kit import export, footage, micro, son_force, son_net, son_propre, sound
from bl_ext.user_default.nemo_kit.units import T as T_
T = T_(); OUT = os.environ.get("AK_OUT") or bpy.app.tempdir; os.makedirs(OUT, exist_ok=True)
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
def va(g):
    try:
        while True: next(g)
    except StopIteration as e: return e.value
def db(x): return 10 * np.log10(float((x ** 2).mean()) + 1e-20)
R, g = 48000, np.random.default_rng(3)
t = np.arange(R * 8) / R
# une « voix » : une note et ses harmoniques, qui monte et descend, par mots de 0,3 s séparés de silences
f0 = 140 + 25 * np.sin(2 * np.pi * .7 * t); phase = 2 * np.pi * np.cumsum(f0) / R
mots = np.clip(np.sin(2 * np.pi * 1.6 * t) * 4, 0, 1)
voix = sum(np.sin(k * phase) / k for k in range(1, 24)) * mots * .06
muet, parle = mots == 0, mots == 1
def ecart(y): return db(voix[parle]) - db((y - voix)[parle])
for nom, b in (("souffle", g.normal(size=len(t))), ("ronflement", sum(np.sin(2 * np.pi * 50 * k * t + k) / k for k in range(1, 9)) + .2 * g.normal(size=len(t)))):
    x = voix + b / b.std() * np.sqrt((voix[parle] ** 2).mean()) * 10 ** (-12 / 20)
    y = va(son_net.nettoie(x[:, None], R, 80, False, False))[:, 0]
    ok(f"{nom} : au moins 14 dB de moins entre les mots", db(x[muet]) - db(y[muet]) > 14, (round(db(x[muet]), 1), round(db(y[muet]), 1)))
    ok(f"{nom} : la voix gagne en netteté", ecart(y) > ecart(x) + 3, (round(ecart(x), 1), round(ecart(y), 1)))
    doux = va(son_net.nettoie(x[:, None], R, 30, False, False))[:, 0]
    ok(f"{nom} : à 30 %, il en reste davantage", db(y[muet]) + 3 < db(doux[muet]) < db(x[muet]) - 5, round(db(doux[muet]), 1))
syll = voix * (.5 + .5 * np.sin(2 * np.pi * 4.3 * t)) ** 2      # comme on parle, syllabe par syllabe : une note tenue, elle, ressemble à un ronflement, et le nettoyage est fait pour la voix
y = va(son_net.nettoie(syll[:, None], R, 80, False, False))[:, 0]; e = db(syll[parle]) - db((y - syll)[parle])
ok("une voix déjà propre ne bouge pas", e > 25, round(e, 1)); ok("la longueur est la même, à l'échantillon près", len(y) == len(syll))
ok("rien de décalé", int(np.argmax(np.correlate(y[R:R * 3:4], syll[R:R * 3:4][2000:-2000], "valid"))) == 2000)
deux = np.stack([voix, voix * .3], 1) + g.normal(size=(len(t), 2)) * .003
y = va(son_net.nettoie(deux, R, 80, True, False)); ok("en deux voies, la gauche et la droite gardent leur place", y.shape == deux.shape and abs(db(y[parle, 0]) - db(y[parle, 1]) - 10.46) < .3, round(db(y[parle, 0]) - db(y[parle, 1]), 2))
bas = np.sin(2 * np.pi * 30 * t) * .3; y = va(son_net.nettoie((voix + bas)[:, None], R, 0, True, False))[:, 0]
ok("les grondements s'en vont, pas la voix", db(y[muet]) < db(bas) - 30 and ecart(y) > 20, (round(db(y[muet]), 1), round(ecart(y), 1)))
s = np.sin(2 * np.pi * 997 * t)[:, None].astype(np.float32); ok("mesure du niveau : la référence de la norme, -3,01 LUFS", abs(son_force.ensemble(son_force.forces(s, R)) + 3.01) < .05, son_force.ensemble(son_force.forces(s, R)))
for k in (.02, .5, 8):
    y = va(son_net.nettoie(np.clip(voix * k, -1, 1)[:, None], R, 0, False, True)); n = son_force.ensemble(son_force.forces(y, R)); ok(f"voix à {k} : amenée à -16 LUFS, sans saturer", abs(n + 16) < 1 and np.abs(y).max() <= .8913, (round(n, 2), round(float(np.abs(y).max()), 3)))
for n, x in (("vide", np.zeros((0, 1))), ("un échantillon", np.ones((1, 1)) * .1), ("un centième", np.ones((480, 1)) * .1), ("un silence", np.zeros((R, 1)))):
    y = va(son_net.nettoie(x, R)); ok(f"{n} : rien ne casse", len(y) == len(x) and np.isfinite(y).all() and (n != "un silence" or not y.any()), len(y))
coupe = np.concatenate([np.zeros(R * 12), voix + g.normal(size=len(t)) * .01, np.zeros(R * 3)]); y = va(son_net.nettoie(coupe[:, None], R, 80, False, False))[:, 0]; z = y[R * 12:R * 20]
ok("un long silence numérique avant et après ne trompe pas la mesure", db(z[muet]) < -40 - 12, round(db(z[muet]), 1))
# ---------------------------------------------------------------- sur un calque
P = os.path.join(OUT, "sale.wav"); micro.ecrit(P, (voix + g.normal(size=len(t)) * .01).astype(np.float32))
avant = open(P, "rb").read()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "projet.blend"))
bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"); s = bpy.context.scene; bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=320, height=180, fps=25, seconds=8, color=(0, 0, 0), mode="2D"); s.frame_set(5)
o = footage.add_sound(bpy.context, P); ou = T.span_of(o, s); T.pick(bpy.context, [o]); bande = lambda: s.sequence_editor.strips_all[o["ak_sid"]]
ok("un son tout neuf n'a rien de plus qu'avant", not {"ak_brut", "ak_net"} & set(o.keys()))
r = bpy.ops.nemo_kit.son_net("EXEC_DEFAULT", bruit=80); N = o["ak_son"]
ok("nettoyer : le calque joue un autre fichier, rangé à côté du projet", r == {"FINISHED"} and N != P and os.path.isfile(N) and os.path.dirname(os.path.dirname(N)) == OUT, (r, N))
ok("la bande de montage le lit, à la même place", os.path.samefile(bpy.path.abspath(bande().sound.filepath), N) and T.span_of(o, s) == ou and round(bande().content_start) == 5 and round(bande().content_duration) == 200, (bande().content_start, bande().content_duration))
ok("le fichier d'origine est intact", open(P, "rb").read() == avant); ok("les réglages sont notés", list(o["ak_net"]) == [80, 1, 1] and os.path.samefile(son_propre.vrai(o), P))
r = bpy.ops.nemo_kit.son_net("EXEC_DEFAULT", bruit=30, niveau=False); ok("recommencer part du son d'origine, dans un nouveau fichier", o["ak_son"] != N and os.path.isfile(N) and list(o["ak_net"]) == [30, 1, 0] and os.path.samefile(son_propre.vrai(o), P), o["ak_son"])
bpy.ops.nemo_kit.sound_fade(do="IN", frames=10); export.mix(s, os.path.join(OUT, "mix"), {"codec": "WAV"}); x, k = son_propre.lit(os.path.join(OUT, "mix.wav")); ok("le son écrit est le nettoyé, avec ses fondus", db(x[int(k * 5 / 25) + int(k * .33):int(k * 5 / 25) + int(k * .6)]) < -45 or db(x[:k // 10]) < -60, db(x[:k // 10]))
zero = dict(bruit=0, grondement=False, niveau=False); r = bpy.ops.nemo_kit.son_net("EXEC_DEFAULT", **zero); ok("tout à zéro : le son d'origine revient", r == {"FINISHED"} and os.path.samefile(bpy.path.abspath(o["ak_son"]), P) and not son_propre.propre(o), (r, o["ak_son"]))
r = bpy.ops.nemo_kit.son_net("EXEC_DEFAULT", **zero); ok("tout à zéro sur un son d'origine : rien ne se fait", r == {"CANCELLED"} and "ak_net" not in o, r)
bpy.ops.nemo_kit.son_net("EXEC_DEFAULT", bruit=30, niveau=False)
# enregistrer, déplacer le projet, rouvrir
F = os.path.join(OUT, "projet.blend"); bpy.ops.wm.save_as_mainfile(filepath=F); bpy.ops.wm.open_mainfile(filepath=F)
s = bpy.context.scene; o = next(x for x in s.objects if x.get("ak_son")); sound.settle(s); T.pick(bpy.context, [o])
ok("rouvert : il joue toujours le son nettoyé, et sait d'où il vient", os.path.isfile(bpy.path.abspath(o["ak_son"])) and son_propre.propre(o) and os.path.samefile(son_propre.vrai(o), P))
r = bpy.ops.nemo_kit.son_brut(); ok("remettre le son d'origine", r == {"FINISHED"} and os.path.samefile(bpy.path.abspath(o["ak_son"]), P) and not {"ak_brut", "ak_net"} & set(o.keys()) and os.path.samefile(bpy.path.abspath(bande().sound.filepath), P), o["ak_son"])
bpy.ops.nemo_kit.son_net("EXEC_DEFAULT"); P2 = os.path.join(OUT, "autre.wav"); micro.ecrit(P2, voix.astype(np.float32)); e = footage.swap(o, P2, s); ok("un autre média : le nettoyage est oublié", not e and o["ak_son"] == P2 and not son_propre.propre(o), e)
# deux calques du même son, et un verrouillé
a, b, c = (footage.add_sound(bpy.context, P) for _ in range(3)); T.pick(bpy.context, [a, b, c]); c.hide_select = True; bpy.ops.nemo_kit.son_net("EXEC_DEFAULT"); ok("deux calques du même son : un seul fichier ; le verrouillé ne bouge pas", a["ak_son"] == b["ak_son"] != P and c["ak_son"] == P, (a["ak_son"], c["ak_son"]))
o = son_propre.pose(bpy.context, P, 40); ok("une prise se pose à l'image où l'on a commencé à parler", T.span_of(o, s)[0] == 40 and s.frame_current == 40 and o["ak_start"] == 40, T.span_of(o, s))
print("FIN")
