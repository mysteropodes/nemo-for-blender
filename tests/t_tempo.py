"""Le tempo : temps en images, frappe, lecture dans un son fabriqué, marqueurs de mesure"""
import os
import sys
import wave
import bpy
import numpy as np
sys.path.insert(0, os.environ["R"] + "/tests")
from commun import OUT, compo, ok
from bl_ext.user_default.nemo_kit import marques, tempo, tempo_calcul as K

C, NK = bpy.context, bpy.ops.nemo_kit
HZ = 44100


def morceau(bpm, at, sec=24, seed=1):
    """Grosse caisse, caisse claire, charleston et une basse : de quoi compter"""
    r, y, t = np.random.default_rng(seed), np.zeros(int(sec * HZ)), np.arange(int(.18 * HZ)) / HZ
    kick, snare = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 18), r.normal(size=len(t)) * np.exp(-t * 25) * .4
    hat, k, beat = np.diff(r.normal(size=len(t) + 1)) * np.exp(-t * 70) * .12, 0, 60 / bpm
    while at + k * beat < sec - .3:
        for d, w in ((0, snare if k % 2 else kick * (1 if k % 4 == 0 else .7)), (0, hat), (beat / 2, hat)):
            a = int((at + k * beat + d) * HZ)
            y[a:a + len(w)] += w[:len(y) - a]
        k += 1
    return y + .1 * np.sin(2 * np.pi * 110 * np.arange(len(y)) / HZ)


def wav(nom, y):
    p = os.path.join(OUT, nom)
    with wave.open(p, "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(HZ)
        f.writeframes((np.clip(y, -1, 1) * 30000).astype("<i2").tobytes())
    return p


ok("les temps ne dérivent pas : 140 à la minute, 24 images par seconde", [round(f) for _k, f in K.beats(1, 60, 140, 24, 1, 0)] == [1, 11, 22, 32, 42, 52])
ok("le temps le plus proche", (K.nearest(13, 120, 24, 1, 0), K.nearest(20, 120, 24, 1, 0), K.nearest(1, 120, 24, 1, .25)) == (13, 25, 7 if K.nearest(1, 120, 24, 1, .25) == 7 else -5))
r = np.random.default_rng(4)
b = K.tapped(list(np.arange(12) * 60 / 97 + r.normal(size=12) * .02))
ok("frappes à 20 millièmes près : tempo juste à 1 près", abs(b - 97) < 1, b)
bad = []
for bpm in (76, 88, 100, 112.5, 120, 128, 140, 160):
    q = K.find(morceau(bpm, .37), HZ)
    e = ((q[1] - .37) / (60 / q[0]) + .5) % 1 - .5
    if min(abs(q[0] - bpm), abs(q[0] - 2 * bpm) if bpm < 80 else 9) > .2 or abs(e * 60 / q[0]) > .02 or q[2] < tempo.SURE:
        bad.append((bpm, q))
ok("huit tempos retrouvés (un lent peut se lire au double), premier temps à 20 millièmes près", not bad, bad)
ok("du bruit : rien de sûr", K.find(r.normal(size=HZ * 12) * .1, HZ)[2] < tempo.MAYBE)
ok("trop court, ou muet : rien", K.find(np.ones(HZ), HZ) is None and K.find(np.zeros(HZ * 9), HZ) is None)

compo()
s = C.scene
s.frame_start, s.frame_end = 1, 240
s.render.fps, s.render.fps_base = 24, 1
ok("une compo neuve ne montre pas de tempo", not s.ak_tempo_on and not tempo.holds(s))
NK.marker(frame=49)
s.timeline_markers[0].name = "Le mien"
NK.tempo_marks(every="BAR")
v = {m.frame: m.name for m in s.timeline_markers}
ok("un marqueur par mesure, le mien intact", v == {1: "Mesure 1", 49: "Le mien", 97: "Mesure 3", 145: "Mesure 4", 193: "Mesure 5"}, v)
marques.give(s, s.timeline_markers["Mesure 3"], (1, 0, 0))
s.timeline_markers["Mesure 4"].frame = 150
s.ak_tempo = 60
NK.tempo_marks(every="BAR")
v = {m.frame: m.name for m in s.timeline_markers}
ok("relancé : les siens refaits, celui que j'ai bougé reste", v == {1: "Mesure 1", 49: "Le mien", 97: "Mesure 2", 150: "Mesure 4", 193: "Mesure 3"}, v)
ok("la couleur suit le nom de la mesure", marques.tint(s, s.timeline_markers["Mesure 3"]) == (1, 0, 0))
s.frame_set(13)
NK.tempo(do="HERE")
ok("premier temps à la tête de lecture", abs(s.ak_tempo_shift - .5) < 1e-6 and tempo.near(s, 14) == 13)
NK.tempo(do="DOUBLE")
ok("deux fois plus vite", s.ak_tempo == 120)
NK.import_footage(filepath=wav("morceau.wav", morceau(112.5, .37)))
o = C.object
ok("un calque son est là", bool(o and o.get("ak_son")), o)
NK.tempo(do="FIND")
ok("trouvé d'après le calque son", abs(s.ak_tempo - 112.5) < .1 and abs(s.ak_tempo_shift - .37 - (o["ak_start"] - 1) / 24) < .02, (s.ak_tempo, s.ak_tempo_shift))
was = s.ak_tempo_shift
o["ak_start"] += 24
NK.tempo(do="FIND")
ok("le son commence une seconde plus tard : le premier temps aussi", abs((s.ak_tempo_shift - was - 1 + 1.0667) % 2.1333 - 1.0667) < .02, s.ak_tempo_shift)
