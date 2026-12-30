"""La force d'un son telle que l'oreille la mesure (norme BS.1770, en LUFS), et de quoi l'amener au bon niveau : les passages faibles un peu remontés, les cris un peu retenus, et aucune saturation.
Aussi les grondements sous la voix. Rien de Blender ici."""
import numpy as np

CIBLE, HAUT = -16.0, -1.0                               # niveau d'une voix pour le web, en LUFS ; plus haute crête, en décibels
PLUS = 30.0                                             # on ne remonte pas plus : au-delà, ce n'est plus une voix qu'on remonterait
GRAVE = 75.0                                            # sous cette fréquence, une voix n'a rien
ECART, SUIT = 6.0, .5                                   # de combien un passage peut être remonté ou retenu, en décibels ; quelle part de son écart est corrigée


def filtre(x, courbe, rate, ordre=8192):
    """Le son passé par une courbe de réponse, sans le décaler. Par morceaux : la longueur du son ne compte pas"""
    r = np.fft.irfft(courbe(np.fft.rfftfreq(ordre, 1 / rate)), ordre)
    r = np.fft.fftshift(r) * np.hanning(ordre + 1)[:-1]
    n, m = 1 << 16, (1 << 16) - ordre
    R, out = np.fft.rfft(r, n)[:, None], np.zeros((len(x) + n, x.shape[1]), np.float32)
    for a in range(0, len(x), m):
        out[a:a + n] += np.fft.irfft(np.fft.rfft(x[a:a + m], n, axis=0) * R, n, axis=0)
    return out[ordre // 2:ordre // 2 + len(x)]


def sans_grondement(x, rate):
    return filtre(x, lambda f: 1 / np.sqrt(1 + (GRAVE / np.maximum(f, 1e-3)) ** 12), rate)


def oreille(f):
    """Ce que la norme fait entendre de chaque fréquence, en amplitude"""
    def bq(b, a, rate=48000):
        z = np.exp(-2j * np.pi * np.minimum(f, rate / 2) / rate)
        return np.abs((b[0] + b[1] * z + b[2] * z * z) / (1 + a[0] * z + a[1] * z * z))
    return bq((1.53512485958697, -2.69169618940638, 1.19839281085285), (-1.69065929318241, .73248077421585)) * bq((1.0, -2.0, 1.0), (-1.99004745483398, .99007225036621))


def forces(x, rate):
    """La force de chaque dixième de seconde, sur quatre dixièmes, en LUFS"""
    y, h = filtre(x, oreille, rate), max(1, rate // 10)
    e = np.pad((y.astype(np.float64) ** 2).sum(1), (0, -len(y) % h)).reshape(-1, h).mean(1)
    e = np.convolve(np.pad(e, (1, 2), mode="edge"), np.ones(4) / 4, "valid")
    return -.691 + 10 * np.log10(e + 1e-12)


def ensemble(F):
    """La force de l'ensemble, sans compter les silences"""
    for seuil in (lambda e: -70.0, lambda e: e - 10):
        moyenne = -.691 + 10 * np.log10(np.mean(10 ** ((F + .691) / 10))) if len(F) else -120.0
        F = F[F > seuil(moyenne)]
    return -.691 + 10 * np.log10(np.mean(10 ** ((F + .691) / 10))) if len(F) else -120.0


def egal(F):
    """De combien monter ou baisser chaque dixième de seconde, en décibels, pour rapprocher les passages les uns des autres. Pendant un silence, rien ne bouge"""
    tout = ensemble(F)
    parle = F > tout - 14
    if not parle.any():
        return np.zeros(len(F))
    d = np.interp(np.arange(len(F)), np.flatnonzero(parle), np.clip((tout - F[parle]) * SUIT, -ECART, ECART))
    k = np.hanning(17)[1:-1]
    return np.convolve(np.pad(d, 7, mode="edge"), k / k.sum(), "valid")


def retenu(x, rate):
    """Aucune crête au-dessus de HAUT : le son baisse juste avant elle, et remonte doucement après"""
    h, haut = max(1, rate // 1000), 10 ** (HAUT / 20)
    c = np.pad(np.abs(x).max(1), (0, -len(x) % h)).reshape(-1, h).max(1)
    if c.max() <= haut:
        return x
    g = np.minimum(1, haut / np.maximum(c, 1e-9))
    q = np.pad(g, (12, 12), constant_values=1)
    q = np.lib.stride_tricks.sliding_window_view(q, 17).min(1)      # le plus bas à huit millièmes près, puis lissé sur autant : jamais au-dessus de ce qu'il faut
    f = np.hanning(11)[1:-1]
    q = np.convolve(q, f / f.sum(), "valid")
    t = (np.arange(len(x)) - h / 2) / h
    return np.clip(x * np.interp(t, np.arange(len(q)), q)[:, None].astype(np.float32), -haut, haut)


def au_niveau(x, rate):
    F = forces(x, rate)
    if ensemble(F) < -65:                               # un silence reste un silence
        return x
    d = egal(F)
    y = x * (10 ** (np.interp(np.arange(len(x)) * 10 / rate, np.arange(len(d)) + .5, d) / 20)).astype(np.float32)[:, None]
    for _ in range(2):                                  # retenir les crêtes baisse un peu l'ensemble : une seconde passe le rattrape
        y = retenu(y * np.float32(10 ** (min(PLUS, CIBLE - ensemble(forces(y, rate))) / 20)), rate)
    return y
