"""Nettoyer une voix : le bruit qui ne change pas (souffle, ventilateur, ronflement) s'apprend dans les moments les plus calmes de chaque bande de fréquences, puis se retire (gain « log-MMSE » d'Ephraim et Malah).
Ensuite les grondements, et le niveau (son_force.py). Rien ne se décale : le son garde sa longueur, à l'échantillon près. Rien de Blender ici."""
import numpy as np
from . import son_force

FENETRE, PART = .0213, 4                                # durée d'un bout, en secondes ; combien de bouts se recouvrent
BAISSE = 30.0                                           # ce que perd le bruit, en décibels, à 100 %
VUE, PAS = 10.0, 5.0                                    # le bruit se mesure sur tant de secondes, toutes les tant : il peut changer en route
LISSE, CALME, REMONTE = 8, 12, 1.42                     # bouts moyennés ; part des moments calmes, en % ; ce qu'il faut rendre à cette mesure prise dans les creux
CREUX, STABLE = 3, 2.0                                  # un vrai bruit est presque aussi fort dans ses plus grands creux : jamais plus de tant de fois moins. Une voix sans bruit y tombe bien plus bas
LENT, TIMIDE = .98, 10 ** -2.5                          # mémoire de la voix d'un bout à l'autre ; plancher de ce qu'on croit entendre
RIEN = 1e-9                                             # énergie d'un silence numérique : ce n'est pas du bruit


def taille(rate):
    return 2 ** int(round(np.log2(FENETRE * rate)))


def _courbe():
    """exp(E1(v) / 2), en table : l'intégrale n'est pas dans NumPy"""
    v = np.logspace(-6, 2, 2000)
    k = np.arange(1, 60)
    fact = np.cumprod(k.astype(np.float64))
    e = np.empty_like(v)
    p = v < 2
    e[p] = -np.euler_gamma - np.log(v[p]) - ((-v[p, None]) ** k / (k * fact)).sum(1)
    q, f = v[~p], 0.0
    for n in range(60, 0, -1):                          # fraction continue
        f = n / (1 + n / (q + f))
    e[~p] = np.exp(-q) / (q + f)
    return np.log(v).astype(np.float32), np.exp(e / 2).astype(np.float32)


LOGV, EXPO = _courbe()


def gain(xi, gamma):
    w = xi / (1 + xi)
    return w * np.interp(np.log(np.maximum(w * gamma, 1e-6)), LOGV, EXPO)


def bouts(x, a, b, n):
    """Les spectres des bouts a à b : bouts × fréquences × voies. x a déjà n échantillons de vide devant"""
    h = n // PART
    f = np.sqrt(np.hanning(n + 1)[:-1]).astype(np.float32)
    q = np.lib.stride_tricks.sliding_window_view(x, n, axis=0)[a * h:(b - 1) * h + 1:h]
    return np.fft.rfft(q * f, axis=-1).astype(np.complex64).transpose(0, 2, 1)


def bruit(P):
    """Le bruit de fond de ces bouts, par fréquence, ou None s'ils sont vides. P : énergies, bouts × fréquences"""
    P = P[P.sum(1) > RIEN]
    if len(P) < LISSE * 4:
        return None
    c = np.cumsum(np.pad(P, ((1, 0), (0, 0))), axis=0, dtype=np.float64)
    bas, N = np.percentile((c[LISSE:] - c[:-LISSE]) / LISSE, (CREUX, CALME), axis=0).astype(np.float32)
    chute = float(np.median(N / np.maximum(bas, 1e-20)))
    return N * REMONTE * min(1.0, STABLE / max(chute, 1e-6)) ** 1.5      # plutôt en laisser que d'abîmer une voix propre


def apprend(x, n, rate):
    """Le bruit au fil du son → (à quels bouts, ce qu'il vaut). Un passage sans aucun son prend celui d'à côté"""
    h, total = n // PART, (len(x) - n) // (n // PART) + 1
    vue, pas = max(1, int(VUE * rate / h)), max(1, int(PAS * rate / h))
    ou, quoi = [], []
    for a in range(0, max(1, total - vue + pas), pas):
        b = min(total, a + vue)
        N = bruit((np.abs(bouts(x, max(0, b - vue), b, n)) ** 2).mean(2))
        if N is not None:
            ou.append((max(0, b - vue) + b) / 2)
            quoi.append(N)
        yield b / total
    return np.array(ou), np.array(quoi)


def retire(x, rate, dose):
    """Le son sans son bruit de fond. dose : de 0 à 1. Générateur : rend l'avancement, puis le son"""
    n = taille(rate)
    h, long = n // PART, len(x)
    x = np.pad(x, ((n, n + h - (long % h)), (0, 0)))
    ou, quoi = yield from part(apprend(x, n, rate), 0, .15)
    if not len(ou):
        return x[n:n + long]
    f, plancher = np.sqrt(np.hanning(n + 1)[:-1]).astype(np.float32), 10 ** (-BAISSE * dose / 20)
    out, total = np.zeros_like(x), (len(x) - n) // h + 1
    voix, lot = np.zeros(n // 2 + 1, np.float32), 256
    for a in range(0, total, lot):
        S = bouts(x, a, min(total, a + lot), n)
        P = (np.abs(S) ** 2).mean(2)
        i = np.clip(np.interp(np.arange(a, a + len(S)), ou, np.arange(len(ou))), 0, len(ou) - 1)
        j, k = i.astype(int), (i % 1).astype(np.float32)[:, None]
        N = np.maximum(quoi[j] * (1 - k) + quoi[np.minimum(j + 1, len(ou) - 1)] * k, 1e-14)
        gamma, G = np.minimum(P / N, 1e4), np.empty_like(P)
        for t in range(len(S)):                         # chaque bout se sert de ce qu'on a gardé de celui d'avant, puis se relit une fois : les débuts de mots restent nets
            xi = np.maximum(LENT * voix + (1 - LENT) * np.maximum(gamma[t] - 1, 0), TIMIDE)
            g = gain(xi, gamma[t])
            voix = g * g * gamma[t]
            G[t] = gain(np.maximum(voix, TIMIDE), gamma[t])
        y = np.fft.irfft((S * np.maximum(G, plancher)[:, :, None]).transpose(0, 2, 1), n, axis=-1) * f
        for t in range(len(y)):
            out[(a + t) * h:(a + t) * h + n] += y[t].T
        yield .15 + .85 * min(1, (a + lot) / total)
    return out[n:n + long] * (2 / PART)


def part(gen, a, b):
    """Un travail qui compte pour la part a à b de l'ensemble"""
    try:
        while True:
            yield a + (b - a) * next(gen)
    except StopIteration as e:
        return e.value


def nettoie(x, rate, bruit_=80, grondement=True, niveau=True):
    """x : échantillons × voies, de -1 à 1. bruit_ : de 0 à 100. Générateur : rend l'avancement de 0 à 1, puis le son"""
    x = np.asarray(x, np.float32)
    if not len(x):
        return x
    x = x.reshape(len(x), -1)
    if grondement:
        x = son_force.sans_grondement(x, rate)
        yield .1
    if bruit_ > 0:
        x = yield from part(retire(x, rate, min(bruit_, 100) / 100), .1, .85)
    if niveau:
        x = son_force.au_niveau(x, rate)
        yield .98
    return x
