"""Le panneau flottant des sons, posé sur le bac à sable : ce qu'il montre, où est chaque chose, et son dessin. Les gestes sont dans edit_sons_main.py"""
import time
import bpy
from . import edit_faire as F, edit_mode as M, sons_biblio as B, sons_ecoute as Ec
from .edit_place import borne, dedans
from .style import ACCENT, ACCENT_HI, BG, PANEL, PANEL2, PANEL3, TEXT
from .text_field import Field

ROSE, OR, GRIS, DIM, LIGNE, TETE, CHAMP, PIED, GAUCHE, CASE = "E88BAE", "FFD37A", "CBC9D2", "B2B0BA", 34, 30, 34, 28, 132, 22
MINI, DEPART = (380, 210), (0, 0, 480, 400)
P = {"ouvert": False, "r": None, "ou": ("", ""), "champ": Field(), "saisie": "", "touche": 0.0, "survol": None, "choisi": None, "defile": 0.0, "defile_g": 0.0, "liste": [], "cle": None, "prend": None, "menu": None}
TOUS = (("", "Tous les sons"), ("*", "Favoris"), ("r", "Récents"))


def ouvre(oui=None):
    P["ouvert"] = not P["ouvert"] if oui is None else oui
    P["saisie"] = P["saisie"] if P["ouvert"] else ""
    P["survol"] = None
    if P["ouvert"]:
        B.relire()
    else:
        Ec.arrete()
    M.redessine()


def montre():
    return P["ouvert"] and M.on()


# ---------------------------------------------------------------- où est chaque chose
def cadre():
    """Le panneau, dans la zone : il y tient toujours, quelle que soit la fenêtre"""
    W, H = M.vue.W, M.vue.H
    if P["r"] is None:
        p = B.etat()["place"]
        P["r"] = tuple(p) if isinstance(p, (list, tuple)) and len(p) == 4 else (W - DEPART[2] - 14, 14, *DEPART[2:])
    x, y, w, h = P["r"]
    w, h = min(max(w, MINI[0]), max(MINI[0], W - 8)), min(max(h, MINI[1]), max(120, H - 8))
    return borne(x, 4, max(4, W - w - 4)), borne(y, 4, max(4, H - h - 4)), w, h


def place(r):
    P["r"] = r
    B.etat()["place"] = [round(v) for v in cadre()]


def colonne():
    """La colonne de gauche : [(genre, (source, rayon), nom affiché)]"""
    L = [("ou", (k, ""), n) for k, n in TOUS]
    for i, n, _d in B.sources():
        L.append(("source", (i, ""), n))
        if P["ou"][0] == i or i == "kit" and P["ou"][0] in {"", "*", "r"}:      # les dossiers de la source ouverte
            L += [("rayon", (i, r), m) for r, m in B.rayons(i)]
    return L


def liste():
    """Les sons montrés. Refaite seulement quand quelque chose a changé"""
    e = B.etat()
    cle = P["champ"].text, P["ou"], B.version(), len(e["etoiles"]) if P["ou"][0] == "*" else 0, tuple(e["recents"][:3]) if P["ou"][0] == "r" else 0
    if cle != P["cle"]:
        if P["cle"] and cle[:2] != P["cle"][:2]:
            P["defile"] = 0.0
        P["cle"], P["liste"] = cle, B.cherche(P["champ"].text, P["ou"])
    return P["liste"]


class Place:                                            # les rectangles du panneau, en points, y vers le bas
    def __init__(self):
        x, y, w, h = self.r = cadre()
        self.tete = x, y, w, TETE
        self.ferme = x + w - 27, y + 4, 22, 22
        self.importe = x + w - 129, y + 5, 98, 20
        self.champ = x + 8, y + TETE + 2, w - 16, CHAMP - 8
        self.vide = x + w - 32, y + TETE + 4, 22, CHAMP - 12
        haut = y + TETE + CHAMP
        self.gauche = x, haut, GAUCHE, h - TETE - CHAMP - PIED
        self.lie = x + 6, y + h - PIED + 3, GAUCHE - 12, 21
        self.sons = x + GAUCHE, haut, w - GAUCHE, h - TETE - CHAMP - PIED
        self.pied = x + GAUCHE, y + h - PIED, w - GAUCHE, PIED
        self.volume = x + GAUCHE + 30, y + h - PIED + 9, 74, 10
        self.survol = x + GAUCHE + 122, y + h - PIED + 4, max(20, w - GAUCHE - 150), 20
        self.coin = x + w - 16, y + h - 16, 16, 16

    def case(self, n):
        x, y, w, _h = self.gauche
        return x + 6, y + 4 + n * CASE - P["defile_g"], w - 12, CASE

    def ligne(self, n):
        x, y, w, _h = self.sons
        return x + 2, y + n * LIGNE - P["defile"], w - 10, LIGNE

    def onde(self, r):
        """La forme d'onde, dans cette ligne"""
        g = r[0] + 34 + max(96, (r[2] - 90) * .46)
        return g, r[1] + 5, max(20, r[0] + r[2] - 66 - g), r[3] - 10


def defile(d, x):
    """La molette : la colonne ou la liste, selon l'endroit"""
    q = Place()
    if x < q.sons[0]:
        P["defile_g"] = borne(P["defile_g"] + d, 0, max(0, len(colonne()) * CASE + 10 - q.gauche[3]))
    else:
        P["defile"] = borne(P["defile"] + d, 0, max(0, len(liste()) * LIGNE - q.sons[3]))
    M.redessine()


def montre_ligne(n):
    """Fait défiler jusqu'à cette ligne"""
    h = Place().sons[3]
    P["defile"] = borne(P["defile"], max(0, (n + 1) * LIGNE - h), n * LIGNE)


def sous(x, y):
    """Ce qu'il y a là : (genre, …), ou None hors du panneau"""
    if not montre():
        return None
    q = Place()
    if not dedans(q.r, x, y):
        return None
    for k in ("ferme", "importe", "lie", "coin", "vide" if P["champ"].text else "champ", "champ", "volume", "survol"):
        if dedans(getattr(q, k), x, y, 4 if k == "volume" else 0):
            return (k,)
    if dedans(q.gauche, x, y):
        n = int((y - q.gauche[1] - 4 + P["defile_g"]) // CASE)
        L = colonne()
        return L[n] if 0 <= n < len(L) else ("fond",)
    if dedans(q.sons, x, y):
        n, L = int((y - q.sons[1] + P["defile"]) // LIGNE), liste()
        if not 0 <= n < len(L) or x > q.sons[0] + q.sons[2] - 9:
            return ("fond",)
        r = q.ligne(n)
        o = q.onde(r)
        if x > r[0] + r[2] - 26:
            return "etoile", n
        return ("onde", n, borne((x - o[0]) / o[2], 0, 1)) if o[0] <= x <= o[0] + o[2] else ("joue" if x < r[0] + 30 else "son", n)
    return ("tete",)


# ---------------------------------------------------------------- la souris passe, des fichiers arrivent
def survole(x, y):
    """La souris passe → vrai si elle est sur le panneau"""
    k, avant = sous(x, y), P["survol"]
    if k != avant:
        P["survol"] = k
        M.redessine()
        if B.etat()["survol"]:
            n, m = (q[1] if q and q[0] in {"son", "joue", "onde"} else None for q in (k, avant))
            if n != m:
                _passe(liste()[n] if n is not None and n < len(liste()) else None)
    return k is not None


def _attend():
    """Les dossiers se lisent à part : le panneau se redessine quand c'est fini, même si la souris ne bouge pas"""
    if B.lit():
        return .1
    M.redessine()
    return None


def _passe(q):
    """Écouter au passage : un court arrêt suffit"""
    cle = P["prend"] = q and q["chemin"]

    def part():
        if cle and P["prend"] == cle and montre() and Ec.ici()[0] != cle:
            Ec.joue(cle, 0.0, B.etat()["force"])
    Ec.arrete()
    if q:
        bpy.app.timers.register(part, first_interval=.16)


def prend(chemins):
    """Range ces fichiers dans « Mes sons », dans le dossier ouvert"""
    s, r = P["ou"]
    try:
        n = B.ajoute(chemins, r if s == "moi" else "")
    except OSError as e:
        return F.dis(str(e))
    if n:
        P["ou"] = "moi", r if s == "moi" else ""
        P["champ"].set("")
        F.dis("C'est rangé dans Mes sons.")
    else:
        F.dis("Ce ne sont pas des sons.")
    M.redessine()


# ---------------------------------------------------------------- le dessin
def _duree(d):
    return "" if not d else f"{d:.1f} s" if d < 10 else f"{int(d // 60)}:{int(d % 60):02d}"


def _onde(q, f, r, c, a, part=None):
    """Les crêtes de ce son sur toute la largeur ; la part déjà entendue est vive"""
    x, y, w, h = r
    if f.d is None or not len(f.d):
        q.rect((x, y + h / 2 - .5, w, 1), c, a * .6)
        return
    n = max(1, int(w / 2.6))
    par, haut = f.duree * Ec.POINTS / n, float(f.d.max()) or 1.0
    for i in range(n):
        j = int(i * par)
        if j >= len(f.d):
            break
        e = max(.5, float(f.d[j:max(j + 1, int((i + 1) * par))].max()) / haut * h * .46)
        vif = part is not None and i / n <= part
        q.rect((x + i * 2.6, y + h / 2 - e, 1.6, 2 * e), "FFFFFF" if vif else c, 1 if vif else a)


def _etoile(q, x, y, r, pleine):
    import math
    S = [(x + math.sin(i * math.pi / 5) * r * (1 if i % 2 == 0 else .45), y - math.cos(i * math.pi / 5) * r * (1 if i % 2 == 0 else .45)) for i in range(10)]
    if pleine:
        for a, b in zip(S, S[1:] + S[:1]):
            q.tri((x, y), a, b, OR)
    else:
        q.trait(S, "8F8E90", 1.1, True)


def _croix(q, r, c):
    x, y = r[0] + r[2] / 2, r[1] + r[3] / 2
    for s in (1, -1):
        q.trait([(x - 4, y - 4 * s), (x + 4, y + 4 * s)], c, 1.4)


def _haut(q, L):
    """Le titre et la recherche"""
    s, C = P["survol"] or ("",), P["champ"]
    x, y, w, _h = L.r
    if B.lit() and not bpy.app.timers.is_registered(_attend):
        bpy.app.timers.register(_attend, first_interval=.1)
    q.mot("Sons", x + 12, y + TETE / 2, 60, TEXT, 12.5)
    q.mot(str(len(liste())) + (" …" if B.lit() else ""), x + 20 + q.large("Sons", 12.5), y + TETE / 2, 80, GRIS, 10.5)
    q.rect(L.importe, PANEL3 if s[0] == "importe" else PANEL2, 1, 5)
    q.mot("Ajouter des sons", L.importe[0] + L.importe[2] / 2, L.importe[1] + 10, 0, TEXT, 10.5, centre=True)
    _croix(q, L.ferme, TEXT if s[0] == "ferme" else DIM)
    r = L.champ
    q.rect(r, BG, 1, 6, ACCENT_HI if P["saisie"] == "champ" else "3A3843", 1.2)
    q.rond(r[0] + 14, r[1] + r[3] / 2 - 1, 4.2, BG, DIM, 1.4)
    q.trait([(r[0] + 17, r[1] + r[3] / 2 + 2), (r[0] + 20.5, r[1] + r[3] / 2 + 5.5)], DIM, 1.6)
    gx, my = r[0] + 28, r[1] + r[3] / 2
    if P["saisie"] == "champ":
        a, b = (gx + q.large(C.text[:i], 11.5) for i in C.sel)
        if b > a:
            q.rect((a, my - 8, b - a, 16), ACCENT, .7, 2)
        elif (time.monotonic() - P["touche"]) % 1.0 < .55:
            q.rect((gx + q.large(C.text[:C.b], 11.5), my - 8, 1.4, 16), ACCENT_HI)
    if C.text:
        q.mot(C.text, gx, my, r[2] - 60, TEXT, 11.5)
        _croix(q, L.vide, TEXT if s[0] == "vide" else DIM)
    else:
        q.mot("Chercher : pluie, impact, clic…", gx, my, r[2] - 40, DIM, 11.5)


def _colonne(q, L):
    s = P["survol"]
    q.rect((*L.gauche[:3], L.gauche[3] + PIED - 4), PANEL2, 1)
    q.rect(L.lie, PANEL3 if s and s[0] == "lie" else "34323A", 1, 5)
    q.mot("Ajouter un dossier", L.lie[0] + L.lie[2] / 2, L.lie[1] + 10.5, 0, TEXT, 10.5, centre=True)
    with q.dedans(L.gauche):
        for n, (genre, v, nom) in enumerate(colonne()):
            r = L.case(n)
            if r[1] > L.gauche[1] + L.gauche[3] or r[1] + CASE < L.gauche[1]:
                continue
            ici, vif = v == P["ou"], s == (genre, v, nom)
            if ici or vif:
                q.rect((r[0], r[1] + 1, r[2], r[3] - 2), ACCENT if ici else PANEL3, 1, 4)
            c = "FFFFFF" if ici else GRIS if genre == "rayon" and not vif else TEXT
            q.mot(nom, r[0] + (18 if genre == "rayon" else 8), r[1] + CASE / 2, r[2] - (24 if genre == "rayon" else 12), c, 11)


def _ligne(q, L, n, x, qui, part):
    r, s = L.ligne(n), P["survol"] or ("",)
    vif, joue, on = len(s) > 1 and s[1] == n and s[0] in {"son", "joue", "onde", "etoile"}, x["chemin"] == qui, x["chemin"] == P["choisi"]
    if vif or on:
        q.rect((r[0], r[1] + 1, r[2], r[3] - 2), ACCENT if on else PANEL3, .3 if on else 1, 5)
    cx, cy, f, o = r[0] + 17, r[1] + r[3] / 2, Ec.forme(x["chemin"]), L.onde(r)
    q.rond(cx, cy, 9.5, ROSE if joue or vif and s[0] == "joue" else "3A3843")
    if joue:
        q.rect((cx - 3, cy - 3, 6, 6), "1B1922", 1, 1)
    else:
        q.tri((cx - 2.6, cy - 4.2), (cx - 2.6, cy + 4.2), (cx + 4.4, cy), "1B1922" if vif and s[0] == "joue" else TEXT)
    q.mot(x["nom"], r[0] + 33, cy, o[0] - r[0] - 39, TEXT if f.duree != 0 else DIM, 11.5)
    _onde(q, f, o, ROSE, .75 if vif or joue else .45, part if joue else None)
    if joue:
        q.rect((o[0] + o[2] * part, o[1], 1.4, o[3]), "FFFFFF")
    elif vif and s[0] == "onde":
        q.rect((o[0] + o[2] * s[2], o[1], 1, o[3]), "FFFFFF", .5)
    d = _duree(f.duree) if f.duree != 0 else "illisible"
    q.mot(d, r[0] + r[2] - 30 - q.large(d, 10), cy, 0, GRIS, 10)
    e = B.numero(x) in B.etat()["etoiles"]
    if e or vif:
        _etoile(q, r[0] + r[2] - 13, cy, 6, e)


def _vide(q, r):
    """Ce qu'on dit quand il n'y a rien"""
    s, t = P["ou"][0], P["champ"].text
    dit = "Lecture des dossiers…" if B.lit() and not B.version() else "Aucun son ne porte ces mots" if t else "Clique l'étoile d'un son pour le retrouver ici" if s == "*" else "Les sons posés sur un montage viennent ici" if s == "r" else \
        "Lâche des fichiers ici, ou ajoute un dossier" if s == "moi" else "Pas de son dans ce dossier"
    q.mot(dit, r[0] + r[2] / 2 - min(r[2] - 20, q.large(dit, 11)) / 2, r[1] + r[3] / 2, r[2] - 20, DIM, 11)


def dessine(q):
    """Par-dessus tout le reste"""
    if not montre():
        return
    q.couche()
    L, T, s = Place(), liste(), P["survol"] or ("",)
    x, y, w, h = L.r
    q.rect((x - 3, y - 1, w + 6, h + 7), "000000", .35, 11)
    q.rect(L.r, PANEL, 1, 8, "4A4853", 1.2)
    _colonne(q, L)
    _haut(q, L)
    qui, part = Ec.ici()
    P["defile"] = borne(P["defile"], 0, max(0, len(T) * LIGNE - L.sons[3]))
    with q.dedans(L.sons):
        n0 = int(P["defile"] // LIGNE)
        for n in range(n0, min(len(T), n0 + int(L.sons[3] // LIGNE) + 2)):
            _ligne(q, L, n, T[n], qui, part)
        if not T:
            _vide(q, L.sons)
    if len(T) * LIGNE > L.sons[3]:
        t = L.sons[3] / (len(T) * LIGNE)
        q.rect((x + w - 7, L.sons[1] + P["defile"] * t, 4, max(18, L.sons[3] * t)), "5A5863", 1, 2)
    v, f = L.volume, B.etat()["force"]
    a, b = v[0] - 18, v[1] + 5
    q.rect((a, b - 2.2, 3.4, 4.4), DIM)
    q.tri((a + 1.6, b), (a + 7, b - 5), (a + 7, b + 5), DIM)
    q.rect((v[0], v[1] + 3.5, v[2], 3), "3A3843", 1, 1.5)
    q.rect((v[0], v[1] + 3.5, v[2] * f, 3), ROSE, 1, 1.5)
    q.rond(v[0] + v[2] * f, v[1] + 5, 5, TEXT)
    k, on = L.survol, B.etat()["survol"]
    q.rect((k[0], k[1] + 4, 12, 12), ACCENT if on else BG, 1, 3, ACCENT_HI if on else "5A5863", 1)
    if on:
        q.trait([(k[0] + 3, k[1] + 10), (k[0] + 5.3, k[1] + 12.6), (k[0] + 9.4, k[1] + 7.4)], "FFFFFF", 1.6)
    q.mot("Écouter au passage", k[0] + 18, k[1] + 10, k[2] - 16, TEXT if s[0] == "survol" else GRIS, 10.5)
    for i in (4, 8, 12):
        q.trait([(x + w - i, y + h - 3), (x + w - 3, y + h - i)], "6A6873", 1)
    q.couche()


def register():
    Ec.APRES.append(M.redessine)


def unregister():
    if bpy.app.timers.is_registered(_attend):
        bpy.app.timers.unregister(_attend)
    P.update(ouvert=False, r=None, saisie="", cle=None, liste=[])
