"""Lire un son à une autre vitesse, qui peut changer en route, s'arrêter ou repartir à l'envers.
Comme une bande : plus lent, donc plus grave. Ou en gardant la hauteur : le son est recousu par petits grains, chacun lu à sa vraie vitesse. Rien de Blender ici."""
import numpy as np

GRAIN, SAUT, CHERCHE = .043, .5, .011                   # durée d'un grain et du plus grand écart où chercher son raccord, en secondes ; part du grain entre deux départs
ARRET, FONDU = .02, .005                                # vitesse sous laquelle le son se tait ; secondes pour entrer et sortir du silence


def bande(son, lu):
    """son : échantillons × voies ; lu : à chaque échantillon rendu, l'endroit lu dans le son, en échantillons"""
    i = np.clip(np.floor(lu).astype(np.int64), 0, len(son) - 2)
    k = np.clip(lu - i, 0, 1).astype(np.float32)[:, None]
    return son[i] * (1 - k) + son[i + 1] * k


def grave(son, vite):
    """Avant d'accélérer : enlève les aigus qui passeraient au-dessus de ce qu'un son peut porter, et reviendraient en sifflements"""
    if vite <= 1.05 or len(son) < 64:
        return son
    F = np.fft.rfft(son, axis=0)
    F[int(len(F) / vite):] = 0
    return np.fft.irfft(F, len(son), axis=0).astype(np.float32)


def grains(son, lu, rate):
    """Le même parcours, à la hauteur d'origine"""
    n = int(rate * GRAIN / 2) * 2
    saut, marge, bord = int(n * SAUT), int(rate * CHERCHE), n * 2
    s = np.pad(son, ((bord, bord), (0, 0)))
    mono = s.mean(axis=1)
    f = .5 - .5 * np.cos(2 * np.pi * np.arange(n) / n)
    out, poids = np.zeros((len(lu) + n, son.shape[1]), np.float32), np.zeros(len(lu) + n, np.float32)
    suite = None                                        # là où le grain d'avant continuerait tout seul
    for k in range(-(n - saut), len(lu), saut):
        m = min(max(k + n // 2, 0), len(lu) - 1)
        va = lu[min(m + saut // 2, len(lu) - 1)] - lu[max(m - saut // 2, 0)]
        sens = -1 if va < 0 else 1
        a = int(round(lu[m])) - n // 2 + bord
        a = min(max(a, marge), len(s) - n - marge)
        if suite is not None and suite[1] == sens and 0 <= suite[0] <= len(s) - n:
            but = mono[suite[0]:suite[0] + n][::4]
            zone = mono[a - marge:a + marge + n][::4]
            c = np.correlate(zone, but, "valid")
            e = np.cumsum(np.concatenate([[0.0], zone.astype(np.float64) ** 2]))
            a += int(np.argmax(c / np.sqrt(e[len(but):len(but) + len(c)] - e[:len(c)] + 1e-6))) * 4 - marge
            a = min(max(a, 0), len(s) - n)
            if abs(a - suite[0]) <= 4:                  # à vitesse normale, le raccord est exact : on ne touche à rien
                a = suite[0]
        g = s[a:a + n][::sens]
        d, q = max(0, -k), k + n
        out[k + d:q] += g[d:] * f[d:, None]
        poids[k + d:q] += f[d:]
        suite = a + sens * saut, sens
    return out[:len(lu)] / np.maximum(poids[:len(lu)], .05)[:, None]


def rejoue(son, lu, rate, garde):
    """Le son lu en suivant ce parcours. garde : la hauteur ne change pas. Une image figée se tait"""
    son = np.asarray(son, np.float32)
    if len(son) < 4 or len(lu) < 2:
        return np.zeros((len(lu), son.shape[1] if son.ndim > 1 else 1), np.float32)
    v = np.abs(np.gradient(lu))
    out = grains(son, lu, rate) if garde else bande(grave(son, float(np.percentile(v, 95))), lu)
    ouvert = ((v > ARRET) & (lu >= 0) & (lu <= len(son) - 1)).astype(np.float32)
    n = max(1, int(rate * FONDU))
    c = np.cumsum(np.pad(ouvert, (n, n), mode="edge"), dtype=np.float64)
    doux = (c[2 * n:] - c[:-2 * n]) / (2 * n)
    return out * np.minimum(doux, 1).astype(np.float32)[:len(out), None]
