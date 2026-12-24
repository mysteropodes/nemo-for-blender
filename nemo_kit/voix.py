"""Quelle bouche pour quel son ? On écoute la voix par petits bouts : le niveau, le souffle, puis l'équilibre entre grave, médium et aigu, qui dit si la bouche est ouverte et si les lèvres avancent.
C'est une proposition : F, V et L ne s'entendent pas assez pour être sûrs, on les pose à la main. Rien de Blender ici."""
import numpy as np

RATE, HOP, WIN = 11000, .01, .03                       # le son est ramené à 11 000 points par seconde, écouté tous les centièmes, par bouts de 30 ms
CLOSED, TEETH, SMALL, WIDE, ROUND, OO = MOUTHS = ("CLOSED", "TEETH", "SMALL", "WIDE", "ROUND", "OO")


def resample(x, rate, to=RATE):
    """Le même son avec moins de points ; ce qui est trop aigu est retiré d'abord"""
    if rate <= to:
        return x, rate
    F = np.fft.rfft(x)
    n = int(len(x) * to / rate)
    return np.fft.irfft(F[:n // 2 + 1], n) * n / len(x), to


def pieces(x, rate):
    """Les bouts écoutés, un par ligne, un tous les centièmes"""
    n, h = int(WIN * rate), HOP * rate
    k = max(1, int(len(x) / h))
    pad = np.pad(x, (n // 2, n))
    at = (np.arange(k) * h).astype(int)
    return pad[at[:, None] + np.arange(n)[None]]


def spectrum(P):
    """L'énergie de chaque bout par fréquence, sans le bruit de fond : celui qu'on entend dans les moments les plus calmes"""
    S = np.abs(np.fft.rfft(P * np.hanning(P.shape[1]), axis=1)) ** 2
    e = S.sum(1)
    return np.maximum(S - 1.5 * S[e <= np.percentile(e, 8)].mean(0), S * 1e-4)


def breath(x, rate):
    """La part du son au-dessus de 3 500 Hz : forte sur s, ch, f"""
    P = pieces(x, rate)
    S = spectrum(P)
    f = np.fft.rfftfreq(P.shape[1], 1 / rate)
    return S[:, f > 3500].sum(1) / np.maximum(S[:, f > 80].sum(1), 1e-12)


def median(v, k):
    """Lisse sans arrondir les bords"""
    p = np.pad(v, (k, k), mode="edge")
    return np.median(np.stack([p[i:i + len(v)] for i in range(2 * k + 1)]), 0)


def balance(P, rate):
    """En décibels : grave contre médium, grave ou médium contre aigu, très aigu contre aigu. Le timbre change d'une voix à l'autre, cet équilibre très peu"""
    S = spectrum(P)
    f = np.fft.rfftfreq(P.shape[1], 1 / rate)
    low, mid, high, a, b = (10 * np.log10(S[:, (f >= p) & (f < q)].sum(1) + 1e-9) for p, q in ((80, 520), (560, 1100), (1200, 3400), (900, 1800), (2000, 3600)))
    return low - mid, np.maximum(low, mid) - high, b - a


def vowels(low, high, thin, drop):
    """La bouche de chaque bout chanté. drop : de combien il est moins fort que ses voisins, en décibels"""
    out = np.full(len(low), 2)
    out[(low < 11) & (high < 26)] = 3                   # a : le médium domine
    out[(high >= 27) & (low < 16.5)] = 4                # o, ou : plus rien d'aigu
    out[(high >= 27) & (low >= 16.5)] = 5
    out[(low > 21.5) & (thin > 1)] = 1                  # i : du grave et du très aigu, lèvres étirées, dents presque jointes
    out[(low > 27) & (high > 24) & (thin < 1) & (drop > 1.5)] = 0       # m, n : la voix passe par le nez
    return out


def dips(db, air, loud):
    """Les creux brefs entre deux sons : les lèvres se touchent, p, b ; après un t ou un k, le souffle est plus aigu et la bouche reste entrouverte → [(début, fin, bouche)]"""
    n, out = len(db), []
    side = lambda i, way: max(db[max(0, i - 12):i + 1] if way < 0 else db[i:i + 13])
    for i in range(1, n - 1):
        if db[i] == db[max(0, i - 6):i + 7].min() and (not out or i >= out[-1][1]):
            top = min(side(i, -1), side(i, 1))
            if top > loud - 16 and top - db[i] > 13:
                a = b = i
                while a > 0 and db[a - 1] < top - 8:
                    a -= 1
                while b < n - 1 and db[b + 1] < top - 8:
                    b += 1
                if (b - a + 1) * HOP <= .2:
                    out.append((a, b + 1, 2 if air[a:b + 3].max() > .3 else 0))
    return out


def listen(x, rate):
    """Une bouche par centième de seconde"""
    x = np.asarray(x, float)
    y, r = resample(x, rate)
    P = pieces(y, r)
    n = len(P)
    db = 20 * np.log10(np.maximum(np.sqrt((P ** 2).mean(1)), 1e-6))
    loud = np.percentile(db, 95)
    if loud < -60:
        return np.zeros(n, int)
    floor = np.percentile(db[db > -90], 5) if (db > -90).any() else -90
    said = db > max(loud - 27, min(floor + 9, loud - 15))
    air = breath(x, rate)[:n]
    air = np.r_[air, np.zeros(n - len(air))]
    hiss = (db > max(loud - 34, floor + 7)) & (air > .45)
    pad = np.pad(db, 12, constant_values=-99)
    drop = np.stack([pad[i:i + n] for i in range(25)]).max(0) - db
    out = np.where(said & ~hiss, vowels(*(median(v, 3) for v in balance(P, r)), drop), 0)
    out[hiss] = 1
    for i, j, m in dips(np.where(hiss, loud, db), air, loud):
        out[i:j] = m
    for i, j in runs(out == 0):                         # un trou trop court pour se voir n'est pas une bouche fermée
        if 0 < i and j < n and (j - i) * HOP < .03:
            out[i:j] = out[i - 1]
    return out


def runs(on):
    """[(début, fin)] des suites vraies"""
    d = np.diff(np.r_[0, np.asarray(on, int), 0])
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def frames(M, fps, count, start=0.0, step=2, early=1):
    """Une bouche par image, chacune tenue au moins step images. start : l'instant du son à la première image, en secondes ; early : de combien d'images la bouche devance le son"""
    votes = np.zeros((count, len(MOUTHS)))
    for f in range(count):
        a, b = ((start + (f + early + d) / fps) / HOP for d in (0, 1))
        q = M[max(0, int(round(a))):max(0, int(round(b)))]
        votes[f] = np.bincount(q, minlength=len(MOUTHS)) / max(len(q), 1)
        if not len(q):
            votes[f, 0] = 1
    votes *= (1.15, .9, .95, 1.1, 1.1, 1.1)             # ce qui se voit le mieux l'emporte : bouche fermée et voyelles franches
    # le meilleur découpage en tenues d'au moins step images, chaque changement coûte un peu
    total = np.vstack([np.zeros(len(MOUTHS)), votes.cumsum(0)])
    best, back = np.full(count + 1, -1e9), [None] * (count + 1)
    best[0] = 0
    for e in range(1, count + 1):
        for n in range(1, min(e, 24) + 1):
            if n < step and e != count:                 # seule la dernière tenue peut être coupée par la fin
                continue
            v = total[e] - total[e - n]
            m = int(v.argmax())
            c = best[e - n] + v[m] - .25
            if c > best[e]:
                best[e], back[e] = c, (e - n, m)
    out, e = [], count
    while e > 0:
        e, m = back[e]
        out.append((e, MOUTHS[m]))
    out.reverse()
    return [q for i, q in enumerate(out) if not i or out[i - 1][1] != q[1]]
