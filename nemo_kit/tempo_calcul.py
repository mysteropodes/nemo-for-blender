"""Le tempo : où tombent les temps et les mesures, le tempo que l'on tape, et celui d'une musique.
Trouver le tempo d'un son : on relève les attaques (ce qui monte d'un coup dans chaque bande de fréquences), puis on cherche le battement régulier qui les explique le mieux."""
import math

LOW, HIGH = 60.0, 200.0                                 # un tempo hors de là se lit au double ou à la moitié
PAUSE = 2.0                                             # au-delà, on recommence à compter les frappes


def beat_frame(k, bpm, fps, start, shift):
    """L'image du temps numéro k. start : première image de la compo ; shift : secondes avant le premier temps"""
    return start + (shift + k * 60.0 / bpm) * fps


def beats(a, b, bpm, fps, start, shift, every=1):
    """[(numéro du temps, image)] entre les images a et b, avant le premier temps aussi"""
    step = 60.0 / bpm * fps
    k0 = math.ceil((a - start - shift * fps) / step - 1e-6)
    k0 += -k0 % every
    out = []
    while beat_frame(k0, bpm, fps, start, shift) <= b + 1e-6:
        out.append((k0, beat_frame(k0, bpm, fps, start, shift)))
        k0 += every
    return out


def nearest(f, bpm, fps, start, shift):
    """L'image du temps le plus proche. Chaque temps s'arrondit seul : la grille ne dérive pas de la musique"""
    return round(beat_frame(round(((f - start) / fps - shift) * bpm / 60.0), bpm, fps, start, shift))


def tapped(times):
    """Le tempo de ces frappes, ou None. Une droite passe par toutes : une frappe un peu à côté compte peu"""
    n = len(times)
    if n < 2:
        return None
    mi, mt = (n - 1) / 2, sum(times) / n
    step = sum((i - mi) * (t - mt) for i, t in enumerate(times)) / sum((i - mi) ** 2 for i in range(n))
    return 60.0 / step if step > 0 else None


# ---------------------------------------------------------------- d'après le son
def attacks(mono, rate, hop=.005):
    """Force des attaques toutes les 5 millièmes de seconde → (tout le son, graves seuls)"""
    import numpy as np
    w, h = 1024 if rate < 30000 else 2048, max(1, int(rate * hop))
    n = 1 + max(0, (len(mono) - w) // h)
    freq = np.fft.rfftfreq(w, 1 / rate)
    edges = np.geomspace(40, min(rate / 2, 12000), 25)
    bands = [np.flatnonzero((freq >= lo) & (freq < hi)) for lo, hi in zip(edges, edges[1:])]
    bands = [q for q in bands if len(q)]
    win, rows = np.hanning(w).astype(np.float32), []
    for a in range(0, n, 2000):                         # par paquets : un long morceau ne remplit pas la mémoire
        at = np.arange(a, min(n, a + 2000))[:, None] * h + np.arange(w)[None]
        p = np.abs(np.fft.rfft(mono[at] * win, axis=1)).astype(np.float32)
        rows.append(np.stack([p[:, q].mean(1) for q in bands], 1))
    p = np.concatenate(rows)
    e, lows = np.log1p(p / (p.mean() + 1e-9) * 10), p[:, :5].mean(1)
    rise = lambda x: np.concatenate([np.zeros(2), np.maximum(x[2:] - x[:-2], 0)])      # les graves gardent leur vraie force : c'est elle qui dit le temps fort
    return np.concatenate([np.zeros(2), np.maximum(e[2:] - e[:-2], 0).mean(1)]), rise(lows), h / rate


def flat(x, wide):
    """Enlève le niveau moyen autour de chaque instant : seules les pointes restent"""
    import numpy as np
    k = np.ones(wide) / wide
    return np.maximum(x - np.convolve(np.pad(x, wide // 2, mode="edge"), k, mode="same")[wide // 2:wide // 2 + len(x)], 0)


def rough(o, step):
    """Le battement qui revient le mieux : corrélation du son avec lui-même, à une, deux, trois et quatre fois l'écart"""
    import numpy as np
    n = len(o)
    f = np.fft.rfft(o - o.mean(), 2 * n)
    c = np.fft.irfft(f * np.conj(f))[:n] / np.arange(n, 0, -1)
    c = c / (c[0] + 1e-12)
    B = np.arange(LOW, HIGH, .25)

    def at(k):
        x = 60.0 / B * k / step
        return np.interp(x, np.arange(n), c, right=0)
    score = at(1) + .8 * at(2) + .4 * at(3) + .8 * at(4) - .5 * at(.5)
    return B, score * np.exp(-.5 * (np.log2(B / 118) / .75) ** 2)


def pulse(o, step, bpm):
    """La force avec laquelle le son suit exactement ce tempo, d'un bout à l'autre"""
    import numpy as np
    t = np.arange(len(o)) * step * bpm / 60.0 * 2j * math.pi
    return sum(abs((o * np.exp(-t * k)).sum()) * w for k, w in ((1, 1.0), (2, .6), (4, .3)))


def fine(o, step, bpm):
    for span, n in ((2.0, 81), (.1, 41)):
        bpm = max((bpm + span * (2 * i / (n - 1) - 1) for i in range(n)), key=lambda b: pulse(o, step, b))
    whole = round(bpm)                                  # une musique faite à l'ordinateur a presque toujours un tempo rond
    return float(whole) if abs(bpm - whole) < .06 or pulse(o, step, whole) > .97 * pulse(o, step, bpm) and abs(bpm - whole) < .2 else round(bpm, 2)


def folded(o, step, period, n=96):
    """Toutes les périodes posées l'une sur l'autre"""
    import numpy as np
    k = ((np.arange(len(o)) * step / period) % 1.0 * n).astype(int) % n
    return np.bincount(k, o, n) / np.maximum(np.bincount(k, minlength=n), 1)


def find(mono, rate, bar=4):
    """→ (tempo, secondes du premier temps fort, confiance de 0 à 1), ou None si le son est trop court ou sans attaque"""
    import numpy as np
    mono = np.asarray(mono, np.float32)[:int(rate * 150)]
    if len(mono) < rate * 4 or not np.abs(mono).max() > 1e-4:
        return None
    whole, low, step = attacks(mono, rate)
    o = flat(whole, int(.4 / step))
    if o.max() <= 0:
        return None
    o = np.minimum(o / (np.percentile(o, 98) + 1e-9), 1.5)
    B, score = rough(o, step)
    bpm = fine(o, step, float(B[score.argmax()]))
    beat = 60.0 / bpm
    g = folded(o, step, beat)
    soft = np.convolve(np.concatenate([g, g, g]), np.hanning(9) / np.hanning(9).sum(), mode="same")[96:192]
    at = int(soft.argmax())
    phase = (at + .5) / 96 * beat
    near = [np.take(g, range(at - 7, at + 8), mode="wrap").mean(), g.mean() + 1e-9]
    sure = (near[0] / near[1] - 1.0) / 2.5
    q = flat(low, int(.4 / step))                       # temps fort : là où les graves attaquent le plus
    t = np.arange(len(q)) * step
    k = np.round((t - phase) / beat).astype(int)
    close = np.abs(t - phase - k * beat) < .06
    first = int(np.argmax([q[close & (k % bar == j)].mean() if (close & (k % bar == j)).any() else 0 for j in range(bar)]))
    lag = .5 * (1024 if rate < 30000 else 2048) / rate  # une attaque se voit dès que la fenêtre la touche
    return bpm, (phase + lag * 1.3 + first * beat) % (beat * bar), max(0.0, min(1.0, float(sure)))
