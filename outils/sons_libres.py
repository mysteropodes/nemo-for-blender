"""Fabrique les sons fournis avec le kit, un calcul par son : aucun enregistrement, aucun emprunt. Ils sont donc à nous, donnés au domaine public (CC0).
  python3 outils/sons_libres.py [dossier]      il faut numpy, scipy et soundfile, sur la machine qui fabrique seulement"""
import os
import re
import sys
import unicodedata
import numpy as np
import soundfile as sf
from scipy import signal as sg

R = 48000
A = np.random.default_rng(7)
SONS = {}


def son(rayon, nom):
    def f(g):
        SONS[rayon, nom] = g
        return g
    return f


# ---------------------------------------------------------------- les briques
def t(d): return np.arange(int(d * R)) / R
def bruit(d): return A.standard_normal(int(d * R))
def env(d, monte=.005, chute=5.0):
    """Monte vite, puis s'éteint : chute dit combien de fois plus vite que la durée"""
    x = t(d)
    return np.minimum(x / monte, 1) * np.exp(-chute * x / d) * np.minimum((d - x) / .01, 1)


def cloche(d, pic=.5, dur=2.0):
    """Une bosse qui culmine à cette part de la durée"""
    x = np.linspace(0, 1, int(d * R))
    return np.where(x < pic, x / pic, (1 - x) / (1 - pic)) ** dur


def voix(f, d=None):
    """Une sinusoïde dont la hauteur suit f"""
    f = np.full(int(d * R), float(f)) if np.isscalar(f) else f
    return np.sin(2 * np.pi * np.cumsum(f) / R)


def pente(a, b, d, k=1.0): return a * (b / a) ** (np.linspace(0, 1, int(d * R)) ** k)


def filtre(x, genre, f, ordre=2): return sg.sosfilt(sg.butter(ordre, f, genre, fs=R, output="sos"), x)


def balaye(x, f, q=2.0):
    """Un filtre passe-bande dont le centre suit f"""
    g = np.tan(np.pi * np.clip(f, 20, R * .45) / R)
    k, a, b, out = 1 / q, 0.0, 0.0, np.empty_like(x)
    for i, v in enumerate(x):
        h = 1 / (1 + g[i] * (g[i] + k))
        bp = h * (g[i] * (v - b) + a)
        bas = b + g[i] * bp
        a, b, out[i] = 2 * bp - a, 2 * bas - b, bp
    return out * k


def salle(x, d=1.2, part=.25, clair=5000):
    """La queue d'une salle, différente à gauche et à droite"""
    x = x if x.ndim == 2 else np.stack([x, x], 1)
    n = int(d * R)
    q = np.stack([filtre(A.standard_normal(n) * np.exp(-6 * np.arange(n) / n), "low", clair) for _ in "gd"], 1)
    q /= np.sqrt((q ** 2).sum(0))
    m = np.stack([sg.fftconvolve(x[:, c], q[:, c]) for c in (0, 1)], 1)
    m[:len(x)] = m[:len(x)] * part + x * (1 - part)
    m[len(x):] *= part
    return m


def cote(x, p):
    """Passe d'un côté à l'autre : p va de -1 à 1"""
    p = (np.asarray(p) + 1) * np.pi / 4
    return np.stack([x * np.cos(p), x * np.sin(p)], 1)


def pose(d, *L):
    """Des sons posés à une seconde donnée : (seconde, son, force)"""
    out = np.zeros((int(d * R), 2))
    for s, x, v in L:
        x = x if x.ndim == 2 else np.stack([x, x], 1)
        i = int(s * R)
        x = x[:max(0, len(out) - i)]
        out[i:i + len(x)] += x * v
    return out


def boucle(x, croise=1.0):
    """La fin rejoint le début sans couture"""
    n = int(croise * R)
    p = np.sqrt(np.linspace(0, 1, n))[:, None]
    y = x[:-n].copy()
    y[:n] = x[:n] * p + x[-n:] * p[::-1]
    return y


def large(d, f): return np.stack([f(bruit(d)), f(bruit(d))], 1)


# ---------------------------------------------------------------- passages
def souffle(d, f, pic, q=1.2, sens=(-.7, .7), corps=.0):
    x = balaye(bruit(d), f, q) * cloche(d, pic, 2.2)
    if corps:
        x += corps * filtre(bruit(d), "low", 260) * cloche(d, pic, 1.6)
    return salle(cote(x, np.linspace(*sens, len(x))), .7, .16)


@son("Souffles", "Passage court")
def _(): return souffle(.38, pente(700, 3200, .38), .55)
@son("Souffles", "Passage vif")
def _(): return souffle(.24, pente(1800, 6200, .24), .6, 1.0)
@son("Souffles", "Passage long")
def _(): return souffle(1.1, 350 + 2600 * cloche(1.1, .55, 1.5), .55, 1.3)
@son("Souffles", "Passage grave")
def _(): return souffle(.8, 120 + 700 * cloche(.8, .5, 1.4), .5, .9, corps=1.2)
@son("Souffles", "Passage doux")
def _(): return filtre(souffle(.9, 400 + 900 * cloche(.9, .5, 1), .5, .7).T, "low", 3500).T
@son("Souffles", "Double passage")
def _(): return pose(1.0, (0, souffle(.34, pente(600, 2900, .34), .55), .8), (.26, souffle(.4, pente(900, 4200, .4), .5, sens=(.7, -.7)), 1))
@son("Souffles", "Page tournée")
def _():
    x = filtre(bruit(.5), "high", 1500) * cloche(.5, .35, 1.4) * (1 + .8 * filtre(bruit(.5), "low", 45) * 12)
    return salle(cote(x, np.linspace(.4, -.5, len(x))), .3, .1)
@son("Souffles", "Rembobinage")
def _():
    f = pente(500, 2600, .9) * (1 + .12 * np.sign(voix(27, .9)))
    return salle((voix(f) * .4 + balaye(bruit(.9), f * 1.6, 3)) * cloche(.9, .7, 1.1), .4, .12)


# ---------------------------------------------------------------- impacts
def coup(f0, f1, d, chute=7.0): return voix(pente(f0, f1, d, .45)) * env(d, .002, chute)


@son("Impacts", "Impact sourd")
def _(): return salle(np.tanh(1.8 * coup(150, 42, .7)) + .35 * filtre(bruit(.7), "low", 900) * env(.7, .001, 26), .8, .14, 2500)
@son("Impacts", "Impact profond")
def _(): return salle(np.tanh(2.4 * coup(95, 27, 2.2, 5)) + .3 * filtre(bruit(2.2), "low", 420) * env(2.2, .002, 14), 2.4, .3, 1500)
@son("Impacts", "Impact de cinéma")
def _():
    x = np.tanh(2.2 * coup(120, 30, 2.6, 4.5)) + .5 * filtre(bruit(2.6), "low", 2600) * env(2.6, .001, 20)
    m = sum(voix(f, 2.6) * env(2.6, .003, 6 + i) for i, f in enumerate((174, 261, 393, 588))) * .12
    return salle(x + m, 3.0, .38, 4200)
@son("Impacts", "Claquement")
def _(): return salle(filtre(bruit(.18), "band", (700, 5200)) * env(.18, .0008, 9), .5, .22)
@son("Impacts", "Bois")
def _(): return salle(sum(voix(f, .3) * env(.3, .001, c) * v for f, c, v in ((410, 13, 1), (935, 19, .6), (1720, 28, .35))) + .2 * bruit(.3) * env(.3, .0005, 60), .35, .12)
@son("Impacts", "Métal")
def _(): return salle(sum(voix(f, 1.6) * env(1.6, .001, 4 + i * 1.3) / (1 + i * .5) for i, f in enumerate((523, 811, 1287, 1873, 2711, 3907))), 1.2, .25)
@son("Impacts", "Verre")
def _():
    L = [(A.uniform(0, .25) ** 1.6 * 1.3, sum(voix(f * k, .5) * env(.5, .0006, 9) / k for k in (1, 2.73)), A.uniform(.15, .6)) for f in A.uniform(2100, 7600, 26)]
    return salle(pose(1.2, (0, filtre(bruit(.2), "high", 2500) * env(.2, .0005, 12), .8), *L), .6, .15, 9000)
@son("Impacts", "Porte")
def _(): return salle(pose(.8, (0, filtre(bruit(.08), "band", (900, 3000)) * env(.08, .001, 8), .5), (.09, np.tanh(2 * coup(130, 60, .5, 10)), 1), (.1, filtre(bruit(.3), "low", 700) * env(.3, .001, 14), .8)), 1.0, .25, 2200)


# ---------------------------------------------------------------- montées
@son("Montées", "Montée courte")
def _(): return salle(balaye(bruit(1.5), pente(300, 7000, 1.5, 1.4), 1.4) * np.linspace(0, 1, int(1.5 * R)) ** 2.4, .4, .12)
@son("Montées", "Montée de tension")
def _():
    d, f = 4.0, pente(110, 440, 4.0, 1.5)
    x = sum(sg.sawtooth(2 * np.pi * np.cumsum(f * k) / R) for k in (1, 1.007, 1.5, 2.01)) * .14
    v = np.linspace(0, 1, int(d * R)) ** 1.8
    return salle((balaye(x + .5 * bruit(d), pente(300, 6000, d, 1.3), .8)) * v * (1 + .35 * voix(pente(4, 16, d))), .9, .2)
@son("Montées", "Cymbale à l'envers")
def _():
    x = filtre(bruit(2.0), "high", 3800) + .15 * sum(np.sign(voix(f, 2.0)) for f in (3110, 4270, 5390, 6630))
    return salle(x * np.linspace(0, 1, int(2 * R)) ** 4, .3, .08, 12000)
@son("Montées", "Descente")
def _(): return salle(voix(pente(900, 55, 1.8, .8)) * env(1.8, .02, 1.6) + .3 * balaye(bruit(1.8), pente(5000, 200, 1.8), 1.2) * env(1.8, .02, 2), 1.4, .25)
@son("Montées", "Battement de cœur")
def _(): return salle(pose(1.7, *((s, np.tanh(1.6 * coup(78, 44, .3, 8)), v) for s, v in ((0, 1), (.27, .7), (.86, 1), (1.13, .7)))), .4, .08, 900)


# ---------------------------------------------------------------- interface
def note(f, d, c=6.0, dur=.0): return (voix(f, d) + .25 * voix(2 * f, d) + dur * voix(3 * f, d)) * env(d, .004, c)


@son("Interface", "Clic")
def _(): return filtre(bruit(.03), "band", (1800, 7000)) * env(.03, .0003, 9) + .4 * voix(2300, .03) * env(.03, .0003, 10)
@son("Interface", "Clic doux")
def _(): return voix(pente(900, 500, .05)) * env(.05, .001, 8)
@son("Interface", "Bulle")
def _(): return voix(pente(320, 980, .11, 1.4)) * env(.11, .004, 4)
@son("Interface", "Pop")
def _(): return voix(pente(760, 210, .09, .6)) * env(.09, .001, 6)
@son("Interface", "Bascule")
def _(): return pose(.16, (0, voix(1300, .03) * env(.03, .0005, 8), .7), (.07, voix(1850, .04) * env(.04, .0005, 8), 1))
@son("Interface", "Succès")
def _(): return salle(pose(.9, (0, note(659.3, .5), .8), (.1, note(830.6, .5), .8), (.2, note(987.8, .7), 1)), .8, .18)
@son("Interface", "Erreur")
def _(): return salle(pose(.5, *((s, filtre(sg.square(2 * np.pi * 165 * t(.14)), "low", 1400) * env(.14, .004, 2.5), 1) for s in (0, .18))), .2, .06)
@son("Interface", "Notification")
def _(): return salle(pose(1.1, (0, note(880, .6, 6, .1), .8), (.13, note(1318.5, .9, 6, .1), 1)), 1.0, .22)
@son("Interface", "Frappe au clavier")
def _():
    s, L = 0.0, []
    while s < 1.8:
        d = .06
        L += [(s, filtre(bruit(d), "band", (1200, A.uniform(3800, 6500))) * env(d, .0005, 11), A.uniform(.5, 1)), (s + .045, filtre(bruit(.03), "band", (2400, 7000)) * env(.03, .0005, 10), .25)]
        s += A.uniform(.07, .19)
    return salle(pose(2.0, *L), .25, .1)
@son("Interface", "Déclencheur photo")
def _(): return salle(pose(.3, (0, filtre(bruit(.04), "band", (1500, 7000)) * env(.04, .0004, 7), 1), (.09, filtre(bruit(.07), "band", (900, 5000)) * env(.07, .0006, 7), .8)), .2, .08)


# ---------------------------------------------------------------- dessin animé
@son("Dessin animé", "Ressort")
def _(): return salle(voix(190 * (1 + .55 * np.exp(-2.6 * t(1.1)) * np.sin(2 * np.pi * (15 - 4 * t(1.1)) * t(1.1)))) * env(1.1, .003, 4) + .3 * voix(382 * (1 + .5 * np.exp(-2.6 * t(1.1)) * np.sin(2 * np.pi * 15 * t(1.1)))) * env(1.1, .003, 6), .3, .08)
@son("Dessin animé", "Sifflet qui monte")
def _(): return salle(voix(pente(480, 2100, .7, 1.2) * (1 + .012 * voix(24, .7))) * cloche(.7, .8, .5) + .05 * bruit(.7) * cloche(.7, .8, 1), .4, .12)
@son("Dessin animé", "Sifflet qui descend")
def _(): return salle(voix(pente(2100, 380, 1.1, .9) * (1 + .012 * voix(24, 1.1))) * cloche(1.1, .1, .5) + .05 * bruit(1.1) * cloche(1.1, .1, 1), .4, .12)
@son("Dessin animé", "Saut")
def _(): return sg.square(2 * np.pi * np.cumsum(pente(210, 860, .22, .8)) / R) * env(.22, .003, 2.5) * .5
@son("Dessin animé", "Goutte")
def _(): return salle(voix(np.concatenate([pente(1500, 640, .025), pente(640, 1650, .11)])) * env(.135, .002, 5), .8, .2)
@son("Dessin animé", "Petits pas pressés")
def _(): return salle(pose(1.3, *((i * .1, (voix(pente(520 if i % 2 else 640, 330, .07)) + .3 * bruit(.07)) * env(.07, .001, 7), .8) for i in range(12))), .2, .08)
@son("Dessin animé", "Étincelles")
def _(): return salle(pose(1.6, *((A.uniform(0, 1.0), note(f, .5, 8), A.uniform(.2, .6)) for f in A.choice([1568, 1760, 2093, 2349, 2637, 3136, 3520, 4186], 22))), 1.4, .3, 11000)


# ---------------------------------------------------------------- ambiances : elles tournent en boucle
def lent(d, f, bas, haut):
    """Une force qui varie doucement"""
    x = filtre(np.concatenate([bruit(4), bruit(d)]), "low", f)[4 * R:]
    x = (x - x.min()) / (x.max() - x.min())
    return bas + (haut - bas) * x


@son("Ambiances", "Vent")
def _():
    d = 13
    return boucle(np.stack([balaye(bruit(d), 260 + 700 * lent(d, .4, 0, 1), 1.6) * lent(d, .35, .2, 1) + .25 * filtre(bruit(d), "low", 160) for _ in "gd"], 1))
@son("Ambiances", "Pluie")
def _():
    d, x = 11, large(11, lambda b: filtre(filtre(b, "high", 900), "low", 9000) * .28)
    g = [(A.uniform(0, d - .1), cote(voix(pente(A.uniform(1800, 4200), 1100, .03)) * env(.03, .001, 7), A.uniform(-.9, .9)), A.uniform(.1, .5)) for _ in range(900)]
    return boucle(x + pose(d, *g))
@son("Ambiances", "Vagues")
def _():
    d = 17
    v = (.5 - .5 * np.cos(2 * np.pi * t(d) / 8)) ** 2.2
    return boucle(np.stack([filtre(bruit(d), "low", 1400) * (.12 + v) + .5 * filtre(bruit(d), "high", 2500) * np.roll(v, int(.7 * R)) ** 1.6 * .5 for _ in "gd"], 1))
@son("Ambiances", "Feu de bois")
def _():
    d, x = 11, large(11, lambda b: filtre(b, "low", 420) * .9)
    x *= lent(d, 3, .5, 1)[:, None]
    g = [(A.uniform(0, d - .1), cote(filtre(bruit(.02), "band", (1300, 7500)) * env(.02, .0004, 8), A.uniform(-.7, .7)), A.exponential(.22)) for _ in range(150)]
    return boucle(x + pose(d, *g) * .9)
@son("Ambiances", "Nuit d'été")
def _():
    d = 11
    g = lambda f, r, p: voix(f, d) * np.clip(voix(r, d), 0, 1) ** 2 * (np.sin(2 * np.pi * t(d) / 1.25 + p) > -.2)
    lisse = lambda x: sg.lfilter([.02], [1, -.98], x)
    return boucle(cote(g(4150, 31, 0), -.6) * .22 + cote(g(4480, 27, 2), .7) * .16 + cote(g(3820, 35, 4), .1) * .1 + large(d, lambda b: lisse(filtre(b, "low", 500)) * .5))
@son("Ambiances", "Fond de pièce")
def _():
    d = 11
    return boucle(large(d, lambda b: filtre(b, "low", 240) * .5 + filtre(b, "low", 2200) * .05) + cote(voix(100, d) * .03 + voix(50, d) * .05, 0.0)) * .6
@son("Ambiances", "Vaisseau")
def _():
    d = 13
    x = sum(voix(f, d) * lent(d, .3, .3, 1) for f in (55, 82, 110.5, 164.6)) * .25
    return boucle(np.stack([x + filtre(bruit(d), "low", 300) * .4 + balaye(bruit(d), 500 + 300 * lent(d, .3, 0, 1), 5) * .5 for _ in "gd"], 1))


# ---------------------------------------------------------------- notes
@son("Notes", "Cloche")
def _(): return salle(sum(voix(660 * k, 2.6) * env(2.6, .002, 4 + 2 * i) / (1 + i) for i, k in enumerate((1, 2.0, 2.76, 5.4, 8.9))), 1.8, .25, 9000)
@son("Notes", "Accord clair")
def _(): return salle(pose(2.6, *((i * .035, note(f, 2.4, 5, .08), .5) for i, f in enumerate((261.6, 329.6, 392, 493.9, 587.3)))), 2.0, .3)
@son("Notes", "Accord sombre")
def _(): return salle(pose(3.0, *((i * .02, filtre(sg.sawtooth(2 * np.pi * f * t(2.8)), "low", 700) * env(2.8, .05, 3.5), .5) for i, f in enumerate((65.4, 98, 130.8, 155.6, 196)))), 2.4, .35, 2500)
@son("Notes", "Arpège")
def _(): return salle(pose(1.9, *((i * .09, note(f, .8, 6, .1), .7) for i, f in enumerate((392, 493.9, 587.3, 784, 987.8, 1174.7, 1568)))), 1.4, .28)
@son("Notes", "Roulement de tambour")
def _():
    L, s = [], 0.0
    while s < 1.9:
        L.append((s, .6 * coup(230, 170, .09, 7) + filtre(bruit(.09), "high", 1200) * env(.09, .001, 6), .3 + .7 * (s / 1.9) ** 1.5))
        s += .048 + A.uniform(-.004, .004)
    return salle(pose(2.7, *L, (1.95, np.tanh(2 * coup(140, 70, .5, 7)) + .8 * filtre(bruit(.5), "high", 2500) * env(.5, .001, 5), 1.5)), .8, .15)


def fichier(s):
    """Un nom de fichier sans accent ni espace, le même sur tous les systèmes"""
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))
    return re.sub("[^a-z0-9]+", "_", s.replace("œ", "oe")).strip("_")


def ecrit(dossier):
    for (rayon, nom), f in SONS.items():
        x = f()
        x = x if x.ndim == 2 else np.stack([x, x], 1)
        x = filtre(x.T, "high", 22).T
        x *= 10 ** (-(9 if rayon == "Ambiances" else 3) / 20) / np.abs(x).max()
        if rayon != "Ambiances":                        # le silence de la fin ne sert à rien
            bruyant = np.nonzero(np.abs(x).max(1) > .0015)[0]
            x = x[:bruyant[-1] + 1]
            n = min(480, len(x) // 4)
            x[-n:] *= np.linspace(1, 0, n)[:, None]
            if np.allclose(x[:, 0], x[:, 1]):
                x = x[:, :1]
        d = os.path.join(dossier, fichier(rayon))
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, fichier(nom) + ".ogg")
        with sf.SoundFile(p, "w", R, x.shape[1], format="OGG", subtype="VORBIS") as s:
            for i in range(0, len(x), R):
                s.write(x[i:i + R])
        print(f"{rayon} / {nom} : {len(x) / R:.2f} s, {os.path.getsize(p) // 1024} Ko")


if __name__ == "__main__":
    ecrit(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nemo_kit", "sons"))
