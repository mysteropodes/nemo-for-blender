"""Régler un son : ce que fait chaque réglage, mesuré ; puis sur un calque : avec le nettoyage et sans, la réverbération qui allonge, le retour en arrière, le projet rouvert, l'écoute"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
import bpy, numpy as np
from bl_ext.user_default.nemo_kit import finder, footage, micro, son_force, son_net_ui, son_propre, son_regle, son_regle_ui, sound
from bl_ext.user_default.nemo_kit.units import T as T_
T = T_(); OUT = os.environ.get("AK_OUT") or bpy.app.tempdir; os.makedirs(OUT, exist_ok=True)
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
def va(g):
    try:
        while True: next(g)
    except StopIteration as e: return e.value
def db(x): return 10 * np.log10(float((np.asarray(x, np.float64) ** 2).mean()) + 1e-20)
def force(x): return son_force.ensemble(son_force.forces(x, R))
def bande(x, a, b): p = np.abs(np.fft.rfft(x[:, 0])) ** 2; f = np.fft.rfftfreq(len(x), 1 / R); return 10 * np.log10(p[(f >= a) & (f < b)].mean() + 1e-20)
R, g = 48000, np.random.default_rng(3); t = np.arange(R * 6) / R; zero = (0,) * 8
bruit = (g.normal(size=len(t)) * .03).astype(np.float32)[:, None]
for i, (nom, a, b) in enumerate((("graves", 30, 60), ("bas", 390, 410), ("presence", 2900, 3100), ("aigus", 13000, 18000))):
    for d in (12, -12):
        q = list(zero); q[i] = d; y = va(son_regle.tout(bruit, R, None, q)); e = bande(y, a, b) - bande(bruit, a, b); loin = 10000 if i < 2 else 60
        ok(f"{nom} à {d:+} dB : sa bande bouge d'autant, pas l'autre bout", abs(e - d) < 1.5 and abs(bande(y, loin, loin * 1.5) - bande(bruit, loin, loin * 1.5)) < .6 and len(y) == len(bruit), round(e, 1))
ok("tout à zéro : le son sort tel quel", np.array_equal(va(son_regle.tout(bruit, R, None, zero)), bruit)); pic = np.zeros((R, 1), np.float32); pic[R // 2] = .5
y = va(son_regle.tout(pic, R, None, (6, -6, 6, -6, 100, 100, 0, 0))); ok("rien ne se décale", int(np.abs(y[:, 0]).argmax()) == R // 2 and len(y) == R, int(np.abs(y[:, 0]).argmax()))
# une phrase : une voyelle, un « s », un silence
voy = sum(np.sin(2 * np.pi * 150 * k * t) / k for k in range(1, 20)) * .08; F = np.fft.rfft(g.normal(size=len(t))); F[np.fft.rfftfreq(len(t), 1 / R) < 5500] = 0; s_ = np.fft.irfft(F, len(t)); s_ *= .08 / s_.std()
k = (t * 5).astype(int) % 3; v, s1 = k == 0, k == 1; phrase = (voy * v + s_ * s1).astype(np.float32)[:, None]; coeur = lambda m: m & (np.abs(t * 5 % 1 - .5) < .3)
for p, mini in ((50, 6), (100, 13)):
    y = va(son_regle.tout(phrase, R, None, (0, 0, 0, 0, p, 0, 0, 0))); ok(f"« s » adoucis à {p} % : le « s » baisse, la voyelle ne bouge pas", db(phrase[coeur(s1)]) - db(y[coeur(s1)]) > mini and abs(db(y[coeur(v)]) - db(phrase[coeur(v)])) < .05, (round(db(phrase[coeur(s1)]) - db(y[coeur(s1)]), 1), round(db(y[coeur(v)]) - db(phrase[coeur(v)]), 3)))
fort = np.where(t % 2 < 1, 1, .15); x = (voy * fort).astype(np.float32)[:, None]; ecart = lambda y: db(y[(t % 2 > .4) & (t % 2 < .9)]) - db(y[(t % 2 > 1.4) & (t % 2 < 1.9)]); L = [ecart(va(son_regle.tout(x, R, None, (0, 0, 0, 0, 0, p, 0, 0)))) for p in (0, 40, 100)]
y = va(son_regle.tout(x, R, None, (0, 0, 0, 0, 0, 100, 0, 0))); ok("compresseur : le fort et le faible se rapprochent, de plus en plus", L[0] - 2 > L[1] and L[1] - 2 > L[2], [round(e, 1) for e in L]); ok("compresseur : la même force au bout", abs(force(y) - force(x)) < 1, (round(force(x), 1), round(force(y), 1)))
mot = np.zeros((R, 1), np.float32); mot[R // 4:R // 2, 0] = voy[:R // 4]
for i, (nom, (dure, _a)) in enumerate(son_regle.LIEUX.items()):
    y = va(son_regle.tout(mot, R, None, (0, 0, 0, 0, 0, 0, 40, i))); ok(f"{nom} : le son s'allonge, en stéréo, et s'éteint", y.shape[1] == 2 and abs(len(y) / R - 1 - dure) < .06 and np.abs(y[-R // 50:]).max() < 1e-3 and db(y[R // 2 + R // 20:R // 2 + R // 5]) > -60 and abs(np.corrcoef(y[R // 2 + 5000:].T)[0, 1]) < .5, y.shape)
ok("le même réglage rend le même son", np.array_equal(va(son_regle.tout(mot, R, None, (1, 0, 0, 0, 0, 30, 40, 0))), va(son_regle.tout(mot, R, None, (1, 0, 0, 0, 0, 30, 40, 0)))))
y = va(son_regle.tout(x * 3, R, (0, 0, 1), (6, 0, 6, 0, 0, 50, 30, 1))); ok("avec « bon niveau » : -16 LUFS, sans saturer", abs(force(y) + 16) < 1.2 and np.abs(y).max() <= .8913, (round(force(y), 2), round(float(np.abs(y).max()), 3)))
y = va(son_regle.tout(x * 5, R, None, (12, 0, 12, 0, 0, 0, 0, 0))); ok("poussé très fort : rien ne sature", np.abs(y).max() <= .8913, round(float(np.abs(y).max()), 3))
for n, z in (("vide", np.zeros((0, 1))), ("un échantillon", np.ones((1, 1)) * .1), ("un centième", np.ones((480, 2)) * .1), ("un silence", np.zeros((R, 1)))):
    y = va(son_regle.tout(z, R, (80, 1, 1), (3, 3, 3, 3, 50, 50, 50, 0))); ok(f"{n} : rien ne casse", np.isfinite(y).all() and len(y) >= len(z), y.shape)
a = time.time(); va(son_regle.tout(np.tile(x, (20, 1)), R, None, (3, -3, 3, 3, 50, 50, 50, 2))); a = time.time() - a; ok("deux minutes de son se règlent vite", a < 25, round(a, 1))
# ---------------------------------------------------------------- sur un calque
P = os.path.join(OUT, "voix.wav"); micro.ecrit(P, phrase); O = bpy.ops.nemo_kit; F = os.path.join(OUT, "projet.blend"); bpy.ops.wm.save_as_mainfile(filepath=F)
O.comp_new("EXEC_DEFAULT"); s = bpy.context.scene; O.comp_settings(preset="CUSTOM", width=320, height=180, fps=25, seconds=12, color=(0, 0, 0), mode="2D"); s.frame_set(5)
o = footage.add_sound(bpy.context, P); T.pick(bpy.context, [o]); ou = T.span_of(o, s); bande_ = lambda o: s.sequence_editor.strips_all[o["ak_sid"]]; meme = lambda a, b: os.path.samefile(bpy.path.abspath(a), b)
r = O.son_regle("EXEC_DEFAULT"); ok("tout à zéro sur un son d'origine : rien ne se fait", r == {"CANCELLED"} and o["ak_son"] == P and "ak_regle" not in o, r)
r = O.son_regle("EXEC_DEFAULT", graves=-3, presence=4, siffle=50); N = o["ak_son"]; ok("régler : un autre fichier, à la même place", r == {"FINISHED"} and N != P and list(o["ak_regle"]) == [-3, 0, 4, 0, 50, 0, 0, 0] and "ak_net" not in o and T.span_of(o, s) == ou and meme(bande_(o).sound.filepath, N), (r, N))
O.son_net("EXEC_DEFAULT", bruit=60); ok("nettoyer ensuite garde les réglages", list(o["ak_net"]) == [60, 1, 1] and list(o["ak_regle"])[:5] == [-3, 0, 4, 0, 50] and meme(son_propre.vrai(o), P))
O.son_regle("EXEC_DEFAULT", reverbe=30, lieu="SALLE"); b = T.span_of(o, s); ok("la réverbération allonge le calque jusqu'à ce qu'elle s'éteigne", b[0] == ou[0] and abs(b[1] - ou[1] - 1.52 * 25) <= 1 and list(o["ak_net"]) == [60, 1, 1], (ou, b))
ok("la bande joue jusqu'au bout", round(bande_(o).content_duration) == b[1] - b[0] + 1, (bande_(o).content_duration, b))
O.son_regle("EXEC_DEFAULT"); ok("réglages remis à zéro : le nettoyage reste, la longueur revient", "ak_regle" not in o and son_propre.propre(o) and T.span_of(o, s) == ou, T.span_of(o, s))
O.son_regle("EXEC_DEFAULT", depart="TELEPHONE"); ok("un style, demandé par un script", tuple(o["ak_regle"]) == son_regle_ui.DEPARTS["TELEPHONE"][1], list(o.get("ak_regle", ())))
O.son_regle("EXEC_DEFAULT", reverbe=30, lieu="PIECE"); bpy.ops.wm.save_as_mainfile(filepath=F); bpy.ops.wm.open_mainfile(filepath=F); s = bpy.context.scene; o = next(x for x in s.objects if x.get("ak_son")); sound.settle(s); T.pick(bpy.context, [o])
ok("rouvert : les réglages sont là, et le calque sait d'où il vient", son_propre.lus(o)[1] == (0, 0, 0, 0, 0, 0, 30, 0) and meme(son_propre.vrai(o), P), son_propre.lus(o))
r = O.son_brut(); ok("le son d'origine revient, avec sa longueur", r == {"FINISHED"} and meme(o["ak_son"], P) and T.span_of(o, s) == ou and not {"ak_brut", "ak_net", "ak_regle"} & set(o.keys()), (T.span_of(o, s), list(o.keys())))
T.give_span(o, s); T.set_span(o, ou[0], ou[0] + 40); sound.settle(s); O.son_regle("EXEC_DEFAULT", reverbe=30, lieu="NEF"); ok("un calque déjà coupé garde sa longueur", T.span_of(o, s) == (ou[0], ou[0] + 40), T.span_of(o, s))
P2 = os.path.join(OUT, "autre.wav"); micro.ecrit(P2, bruit); e = footage.swap(o, P2, s); ok("un autre média : les réglages sont oubliés", not e and not son_propre.propre(o) and "ak_regle" not in o, e)
for n, (_nom, q) in son_regle_ui.DEPARTS.items(): ok(f"point de départ {n} : complet", len(q) == 8 and all(isinstance(v, int) for v in q) and 0 <= q[7] < 3 and all(abs(v) <= 24 for v in q[:4]) and all(0 <= v <= 100 for v in q[4:7]))
class Clic:                                            # ce que reçoit le bouton « Écouter » : les réglages, sans les méthodes
    ecoute, bl_rna = True, bpy.ops.nemo_kit.son_regle.get_rna_type(); graves, bas, presence, aigus, siffle, compresse, reverbe, lieu = 3, 0, 3, 0, 0, 40, 30, "SALLE"
import aud
try: aud.Device().volume; sortie = True
except aud.error as e: sortie = False; print("Pas de sortie son sur cette machine :", e)
c = Clic(); son_net_ui._ecoute(c, bpy.context); ok("écouter : le bouton se relève" + (", le son joue" if sortie else ", sans sortie son rien ne casse"), not c.ecoute and bool(son_net_ui._joue[0]) == sortie)
c.ecoute = True; son_net_ui._ecoute(c, bpy.context); ok("recliquer fait taire", not sortie or son_net_ui._joue[0] is None); son_net_ui.tais()
ok("la recherche le trouve", any(x[2] == "nemo_kit.son_regle" for x in son_regle_ui.FIND))
print("FIN")
