"""Le tri de la console, sans Blender : quelles commandes répondent à ce qu'on tape, et dans quel ordre."""
import bisect
import functools
import unicodedata


def nu(t):
    """Sans accents ni majuscules"""
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c)).replace("œ", "oe").replace("’", "'")


RANGS = [c.encode("gb2312") for c in "啊芭擦搭蛾发噶哈击喀垃妈拿哦啪期然撒塌挖昔压匝"]      # dans le jeu GB 2312, les caractères courants se suivent par ordre de pinyin : le premier de chaque lettre
LETTRES = "abcdefghjklmnopqrstwxyz"
A_PART = dict(zip("重调弹渲骼漩阈浏镂", "cttxgxyll"))       # deux prononciations, ou hors des caractères courants


@functools.lru_cache(None)                              # la console les demande toutes à chaque ouverture
def initiales(t):
    """« 高斯模糊 » → « gsmh ». La console lit le clavier lettre par lettre, sans la saisie chinoise : ces initiales, ou le nom anglais, y mènent. Vide sans caractère chinois"""
    out, vu = "", False
    for c in t.lower():
        g = c.encode("gb2312", "ignore")
        if c in A_PART or RANGS[0] <= g < b"\xd7\xfa":
            out, vu = out + (A_PART.get(c) or LETTRES[bisect.bisect(RANGS, g) - 1]), True
        elif c.isascii() and c.isalnum():
            out += c
    return out if vu else ""


def _mots(t):
    return "".join(c if c.isalnum() else " " for c in t).split()


def _note(q, t):
    """Un mot tapé contre un nom : début du nom, début d'un mot, milieu d'un mot, initiales, puis lettres dans l'ordre. 0 : rien à voir"""
    if not t:
        return 0
    if t == q:
        return 120
    if t.startswith(q):
        return 100
    M = _mots(t)
    if any(m.startswith(q) for m in M):
        return 80
    if len(q) > 1 and "".join(m[0] for m in M).startswith(q):
        return 65
    if q in t:
        return 50
    if len(q) < 3:
        return 0
    i, debut = 0, None
    for n, c in enumerate(t):                           # « gblr » trouve « gaussian blur », si les lettres ne sont pas trop éparpillées
        if c == q[i]:
            debut = n if debut is None else debut
            i += 1
            if i == len(q):
                return 25 if n - debut < 3 * len(q) else 0
    return 0


def note(tape, nom, autres=(), usage=0):
    """Tous les mots tapés doivent répondre, dans le nom ou dans un de ses autres noms. nom, autres : déjà passés par nu()"""
    total = 0
    for q in nu(tape).split():
        a = _note(q, nom)
        b = max((_note(q, t) for t in autres), default=0)
        n = max(a, b * .85)
        if not n:
            return 0
        total += n
    return total + min(usage, 20) - min(len(nom), 60) * .05


def tri(tape, L, usages, combien=60):
    """Numéros des entrées, la meilleure d'abord. L : [(clé, nom, autres noms, avance)]"""
    if not tape.strip():
        return sorted((i for i, e in enumerate(L) if usages.get(e[0])), key=lambda i: -usages[L[i][0]])[:combien]
    N = [(s + av if s else 0, -i) for i, (k, n, a, av) in enumerate(L) for s in (note(tape, n, a, usages.get(k, 0)),)]
    return [-i for n, i in sorted((q for q in N if q[0] > 0), reverse=True)[:combien]]
