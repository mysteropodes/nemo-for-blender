"""Régler un son : égaliseur, « s » adoucis, compresseur, réverbération. Et l'ordre de tout ce qu'on peut faire à un son, nettoyage compris.
Rien ne se décale. La réverbération, elle, continue après la fin : le son s'allonge d'autant. Rien de Blender ici."""
import numpy as np
from . import son_force, son_net

BANDES = 120, 400, 3000, 8000                           # graves, bas-médiums, présence, aigus, en hertz : les deux bouts sont des plateaux, le milieu des bosses
LIEUX = {"PIECE": (.5, .006), "SALLE": (1.5, .02), "NEF": (3.8, .045)}      # secondes avant que l'écho s'éteigne, et avant qu'il commence
CLES = "graves", "bas", "presence", "aigus", "siffle", "compresse", "reverbe", "lieu"        # dans l'ordre où le calque les note (son_propre.py) : ne pas changer
ORDRE = tuple(LIEUX)
SIFFLE, FORT_S = 4500.0, 15.0                           # où commencent les « s » ; ce qu'ils perdent au plus, en décibels


def vide(r):
    """Ces réglages ne font-ils rien ?"""
    return not r or not any(r[:7])


def egalise(x, rate, db):
    """db : les quatre bandes, en décibels"""
    def courbe(f):
        o = [np.log2(np.maximum(f, 1) / b) for b in BANDES]
        return 10 ** ((db[0] / (1 + np.exp(o[0] * 5)) + db[1] * np.exp(-(o[1] / 1.0) ** 2) + db[2] * np.exp(-(o[2] / 1.1) ** 2) + db[3] / (1 + np.exp(-o[3] * 5))) / 20)
    return son_force.filtre(x, courbe, rate)


def _pas(x, rate, s):
    """La force moyenne de chaque pas de s secondes → (énergies, échantillons par pas)"""
    h = max(1, int(rate * s))
    return np.pad((x.astype(np.float64) ** 2).mean(1), (0, -len(x) % h)).reshape(-1, h).mean(1), h


def _suit(x, db, h, doux):
    """Applique un gain en décibels donné par pas de h échantillons, lissé sur « doux » pas"""
    k = np.hanning(doux * 2 + 3)[1:-1]
    g = 10 ** (np.convolve(np.pad(db, doux, mode="edge"), k / k.sum(), "valid") / 20)
    return x * np.interp((np.arange(len(x)) - h / 2) / h, np.arange(len(g)), g).astype(np.float32)[:, None]


def adoucit(x, rate, part):
    """Un « s » se reconnaît à ce que presque toute sa force est dans l'aigu ; seul son aigu baisse, et seulement pendant qu'il siffle"""
    if rate < SIFFLE * 2.5:
        return x
    haut = son_force.filtre(x, lambda f: 1 / np.sqrt(1 + (SIFFLE / np.maximum(f, 1e-3)) ** 12), rate)
    (h, n), (e, _n) = _pas(haut, rate, .002), _pas(x, rate, .002)
    quoi = np.clip((h / (e + 1e-12) - .3) / .4, 0, 1) * (e > e.max() * 1e-5)
    return x + _suit(haut, -FORT_S * part * quoi, n, 3) - haut


def compresse(x, rate, part):
    """Ce qui dépasse le niveau moyen est retenu, puis l'ensemble retrouve sa force. part : de 0 à 1, de 1 pour 1 à 6 pour 1"""
    avant = son_force.ensemble(son_force.forces(x, rate))
    if avant < -65:
        return x
    e, h = _pas(x, rate, .005)
    trop = np.maximum(0, 10 * np.log10(e + 1e-12) - (avant - 8)) * (1 - 1 / (1 + 5 * part * part))
    vite, lent, g = np.exp(-5 / 8), np.exp(-5 / 140), 0.0      # retient en 8 ms, relâche en 140
    out = np.empty(len(trop))
    for i, v in enumerate(trop.tolist()):
        k = vite if v > g else lent
        g = v + (g - v) * k
        out[i] = g
    y = _suit(x, -out, h, 1)
    return y * np.float32(10 ** ((avant - son_force.ensemble(son_force.forces(y, rate))) / 20))


def echo(rate, lieu):
    """La réponse d'un lieu : un nuage de hasard qui s'éteint, l'aigu avant le grave, différent à gauche et à droite. Toujours le même hasard : le même réglage rend le même son"""
    dure, attend = LIEUX[lieu]
    n, a = int(dure * rate), int(attend * rate)
    t, g, out = np.arange(n) / rate, np.random.default_rng(7), np.zeros((n + a, 2))
    f = np.fft.rfftfreq(n, 1 / rate)
    for b, k in ((200, 1.0), (800, 1.0), (2500, .75), (6000, .45), (12000, .25)):
        q = np.exp(-(np.log2(np.maximum(f, 1) / b) / .8) ** 2)
        for c in (0, 1):
            out[a:, c] += np.fft.irfft(np.fft.rfft(g.normal(size=n)) * q, n) * 10 ** (-3 * t / (dure * k)) / b ** .5
    out[a:a + 64] *= np.linspace(0, 1, 64)[:, None]
    return out / np.sqrt((out ** 2).sum(0))


def convolue(x, r):
    n = 1 << int(np.ceil(np.log2(len(r) * 2 + 65536)))
    m, R, out = n - len(r), np.fft.rfft(r, n, axis=0), np.zeros((len(x) + n, r.shape[1]), np.float32)
    for a in range(0, len(x), m):
        out[a:a + n] += np.fft.irfft(np.fft.rfft(x[a:a + m], n, axis=0) * R, n, axis=0)
    return out[:len(x) + len(r)]


def reverbe(x, rate, part, lieu):
    """Le son, et le lieu autour, en stéréo"""
    if x.shape[1] == 1:                                 # Blender joue une seule voie moins fort de chaque côté : la même force, en deux
        x = np.repeat(x, 2, axis=1) * np.float32(.5 ** .5)
    x = x[:, :2]
    y = convolue(x, echo(rate, lieu))
    y *= np.float32(part * np.sqrt((x ** 2).sum() / ((y ** 2).sum() + 1e-12)))      # part : la force du lieu, comparée à celle du son
    y[:len(x)] += x * np.float32(1 - .6 * part ** 2)      # très loin, on entend surtout le lieu
    return y


def tout(x, rate, net=None, regle=None):
    """Tout ce qui est demandé à ce son. net : (bruit en %, grondement, niveau) ; regle : voir CLES. Générateur : l'avancement de 0 à 1, puis le son"""
    x = np.asarray(x, np.float32)
    if not len(x):
        return x
    x, niveau = x.reshape(len(x), -1), bool(net and net[2])
    if net:
        x = yield from son_net.part(son_net.nettoie(x, rate, net[0], bool(net[1]), False), 0, .7)
    if not vide(regle):
        *db, siffle, serre, loin, lieu = regle
        for oui, fait in ((siffle, lambda x: adoucit(x, rate, siffle / 100)), (any(db), lambda x: egalise(x, rate, db)), (serre, lambda x: compresse(x, rate, serre / 100))):
            if oui:
                x = fait(x)
                yield .8
        if loin:
            if niveau:                                  # la voix à son niveau, puis le lieu autour
                x = son_force.au_niveau(x, rate)
            x = reverbe(x, rate, loin / 100, ORDRE[int(lieu)])
            yield .9
    if niveau:
        x = son_force.au_niveau(x, rate)
        yield .98
    return x if vide(regle) else son_force.retenu(x, rate)
