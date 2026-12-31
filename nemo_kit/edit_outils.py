"""Les outils d'un montage ouvert en grand : ajuster, rogner et refermer, déplacer une coupe, étirer, glisser le contenu, faire coulisser, prendre la suite, et tirer plusieurs plans ensemble"""
import bpy
from . import commands, edit_clips as ec, edit_faire as F, edit_mode as M, edit_range as er, edit_rogne as rg, edit_son
from .edit_film import POSE
from .edit_place import colle
from .reperes import T

GRAND = (("V", "Sélection", "RESTRICT_SELECT_OFF"), ("T", "Ajuster : le bon geste selon l'endroit", "MOD_TIME"), ("A", "Prendre toute la suite", "TRACKING_FORWARDS"), ("B", "Rogner et refermer", "TRACKING_BACKWARDS"), ("N", "Déplacer une coupe", "ARROW_LEFTRIGHT"),
         ("R", "Étirer la vitesse", "MOD_LENGTH"), ("C", "Couper", "SEQ_SPLITVIEW"), ("Y", "Glisser le contenu", "UV_SYNC_SELECT"), ("U", "Faire coulisser", "SNAP_MIDPOINT"), ("H", "Se promener", "VIEW_PAN"))
MODES = {"B": rg.SUITE, "N": rg.COUPE, "R": rg.VITESSE, "Y": rg.DEDANS, "U": rg.ENTRE}
FAITS = {rg.SUITE: "Rogner et refermer", rg.COUPE: "Déplacer une coupe", rg.VITESSE: "Étirer la vitesse", rg.DEDANS: "Glisser le contenu", rg.ENTRE: "Faire coulisser"}
FORMES = {rg.SUITE: "MOVE_X", rg.COUPE: "MOVE_X", rg.VITESSE: "MOVE_X", rg.DEDANS: "SCROLL_X", rg.ENTRE: "SCROLL_X"}
PASSE = object()                                        # ce clic n'est pas pour nous


def change(o):
    """Prend cet outil"""
    M.E["outil"], M.E["conseil"], M.E["trou"] = o, MODES.get(o, o), None


def grand():
    """Le montage ouvert en grand, ou None"""
    return M.vue.ouvert if M.vue.ouvert and M.scene_de(M.vue.ouvert) else None


def fixe(i, c):
    """Pourquoi on ne touche pas à ce plan, ou une chaîne vide"""
    if POSE in c.k:
        return "Ce montage est posé par les flèches du plan : c'est là que son ordre se change."
    return "Cette piste est verrouillée." if ec.nom_piste(c.son, c.piste) in ec.verrous(M.scene_de(i)) else ""


def libres(i):
    """Les plans de ce montage qu'on peut toucher"""
    return [c for c in M.montage(i).clips if c.k and not fixe(i, c)]


# ---------------------------------------------------------------- quel geste ici
def quoi(q, x, y, outil, cmd=False):
    """(mode, bord) de ce que ferait un clic ici avec cet outil, ou None"""
    if q[0] != "clip":
        return None
    i, m = q[1], M.montage(q[1])
    c, b = m.clip(q[2]), M.place(er.mesure(), q[1]).boite(m.clip(q[2]))
    bord = -1 if x < b[0] + b[2] / 2 else 1
    if outil == "V":
        return (rg.SUITE, bord) if cmd and q[3] else None
    if outil == "T":
        d = min(x - b[0], b[0] + b[2] - x)
        if d < min(10, b[2] / 4):
            return rg.COUPE if d < 4 and rg.voisins(m, c)[bord > 0] else rg.SUITE, bord
        return rg.DEDANS if y < b[1] + b[3] / 2 and rg.glisse_dedans(c) else rg.ENTRE, 0
    mode = MODES.get(outil)
    if mode == rg.COUPE and i[0] == "z" or mode is None:
        return None
    return mode, 0 if mode in {rg.DEDANS, rg.ENTRE} else bord


def survol(q, x, y, event):
    """Le curseur à montrer, ou None si c'est au plan de choisir. Retient ce que dit la ligne d'aide"""
    o = M.E["outil"]
    k = edit_son.touche(q, x, y) if o == "V" else None
    g = None if k else quoi(q, x, y, o, event.ctrl or event.oskey)
    M.E["conseil"] = "son" if k else g[0] if g else "" if o == "T" else MODES.get(o, o)
    return "MOVE_Y" if k == "volume" else "MOVE_X" if k else FORMES[g[0]] if g else "SCROLL_X" if o == "A" else None


# ---------------------------------------------------------------- un geste commence
def prend(context, q, b, event):
    """Un clic dans le montage ouvert → le geste, None si tout est fait, ou PASSE"""
    i, o = grand(), M.E["outil"]
    m, x, y = M.montage(i), b["x"], b["y"]
    c = m.clip(q[2]) if q[0] == "clip" else None
    if q[0] not in {"clip", "edit", "fond"} or o in "HC" and c is None:
        return PASSE
    non = fixe(i, c) if c else ""
    if non and not (o == "V" and POSE in c.k):
        F.dis(non)
        return None
    if o == "A":
        return _suite(context, i, m, c, b, event.shift)
    if c is None:
        return _vide(i, m, b, event) if q[0] == "edit" else PASSE
    k = edit_son.touche(q, x, y) if o == "V" else None
    if k:
        g = edit_son.prend(context, i, c, k, b, event)
        if g is None:                                   # remis à 0 dB d'un clic
            F.fini("Volume")
        return g
    g = quoi(q, x, y, o, event.ctrl or event.oskey)
    if g:
        return _rogne(context, i, c, g, b)
    cle = "clip", i, c.k.name
    if o != "V" or q[3] or event.shift or not (event.alt or cle in M.sel and len(M.clips_choisis()) > 1):
        return PASSE
    if cle not in M.sel:
        choisit(context, i, [c])
    return _groupe(i, c, [k for j, k in M.clips_choisis() if j == i], b, event.alt)


def choisit(context, i, L):
    """Choisit ces plans, et leurs calques"""
    M.sel[:] = [("clip", i, c.k.name) for c in L]
    M.montre(context, i)
    if L:
        T().pick(bpy.context, [c.k for c in L])


def _vide(i, m, b, event):
    """Dans le vide : un cadre à tracer, et le trou sous la souris à refermer"""
    L = M.place(er.mesure(), i)
    if not event.shift:
        M.sel.clear()
    r = next((r for r in range(len(m.pistes)) if L.y + L.Y[r] <= b["y"] <= L.y + L.Y[r] + L.A[r]), None)
    if r is not None:
        n, son = m.piste(r)
        f = m.debut + int(L.t(b["x"]) * m.ips)
        if rg.trou(m, son, n, f) and m.nom(r) not in ec.verrous(M.scene_de(i)):
            M.E["trou"] = i, son, n, f
    return {**b, "k": "cadre"}


def _suite(context, i, m, c, b, une):
    f = c.a if c else m.image(M.place(er.mesure(), i).t(b["x"]))
    L = [q for q in libres(i) if q.a >= f and not (une and c and (q.son, q.piste) != (c.son, c.piste))]
    if not L:
        return None
    choisit(context, i, L)
    return _groupe(i, c or min(L, key=lambda q: q.a), L, b, False)


def _groupe(i, c, L, b, copie):
    L = [q for q in L if not fixe(i, q)]
    return {**b, "k": "groupe", "m": i, "cle": c.k.name, "L": [(q.k.name, q.son, q.piste, q.s, q.d, q.nom) for q in L], "s": c.s, "dur": c.d, "son": c.son, "piste": c.piste, "copie": copie, "d": 0, "dp": 0}


def _rogne(context, i, c, g, b):
    mode, bord = g
    if i[0] == "z" and mode in {rg.SUITE, rg.ENTRE, rg.COUPE}:
        return F.dis("Dans un film, ce geste dérangerait l'ordre des flèches. Ouvre le montage lui-même.")
    if mode == rg.DEDANS and rg.glisse_dedans(c) is None:
        return F.dis("Il n'y a que dans une vidéo ou un son que le contenu défile.")
    if mode == rg.VITESSE and c.son:
        return F.dis("La vitesse d'un son seul ne se change pas ici.")
    choisit(context, i, [c])
    return {**b, "k": "rogne", "m": i, "cle": c.k.name, "mode": mode, "bord": bord, "R": None}


# ---------------------------------------------------------------- pendant
def suit(context, g, x, y):
    """La souris avance → vrai si ce geste est à nous"""
    if g["k"] == "rogne":
        _suit_rogne(g, x)
    elif g["k"] == "groupe":
        _suit_groupe(g, x, y)
    elif g["k"] == "son":
        edit_son.suit(g, x, y)
    else:
        return False
    return True


def _points(i, m, sauf):
    """Les secondes où l'on se colle : coupes qui ne bougent pas, tête de lecture, marqueurs"""
    s, t = M.scene_de(i), M.tete(i)
    return [0.0, *([] if t is None else [t]), *(m.temps(q.frame) for q in s.timeline_markers), *(v for c in m.clips if c.k and c.k.name not in sauf for v in (c.s, c.s + c.d))]


def _aimante(g, i, L, s, d=0.0, fin=False):
    M.E["trait"] = None
    if M.E["aimant"]:
        s, trait = colle(g["P"], s, d, 9 / L.pps, True, fin)
        if trait is not None:
            M.E["trait"] = i, trait
    return s


def _suit_rogne(g, x):
    s, i = M.scene_de(g["m"]), g["m"]
    if g["R"] is None:
        R = g["R"] = rg.Rogne(bpy.context, s, g["cle"], g["mode"], g["bord"])
        m = ec.lis(s)
        c = m.clip(g["cle"])
        g["P"], g["s"], g["dur"] = _points(i, m, {*R.pour, *(q[0] for q in R.apres)}), c.s + (c.d if g["bord"] > 0 else 0), c.d
    R, m, L = g["R"], ec.lis(s), M.place(er.mesure(), i)
    v = g["s"] + (x - g["x0"]) / L.pps
    if g["mode"] != rg.DEDANS:
        v = _aimante(g, i, L, v, g["dur"] if g["mode"] == rg.ENTRE else 0.0, g["mode"] == rg.ENTRE)
    avant = R.d
    d = R.va(round((v - g["s"]) * m.ips))
    a, b, _z = R.la[g["cle"]]
    f = R.image()
    if g["mode"] == rg.DEDANS and not a <= s.frame_current <= b:
        f = a
    if d != avant:
        s.frame_set(s.frame_current if f is None else f)
    g["mot"] = mot(d, m.clip(g["cle"]).d, m.ips)


def mot(d, long, ips):
    """Ce qui s'écrit près de la souris : le décalage, et la durée du plan"""
    return f"{d:+d}  ({d / ips:+.2f} s)   {long:.2f} s".replace(".", ",")


def _suit_groupe(g, x, y):
    i = g["m"]
    m, L = M.montage(i), M.place(er.mesure(), i)
    if "P" not in g:
        g["P"] = _points(i, m, () if g["copie"] else {q[0] for q in g["L"]})
    v = _aimante(g, i, L, g["s"] + (x - g["x0"]) / L.pps, g["dur"], True)
    g["d"] = max(round((v - g["s"]) * m.ips), -min(round(q[3] * m.ips) for q in g["L"]))
    r = L.rang(y, "a" if g["son"] else "v")
    dp = m.piste(r)[0] - g["piste"]
    g["dp"] = max(dp, 1 - min(q[2] for q in g["L"] if q[1] == g["son"]))
    V = ec.verrous(M.scene_de(i))
    g["non"] = any(ec.nom_piste(q[1], q[2] + (g["dp"] if q[1] == g["son"] else 0)) in V for q in g["L"])
    g["mot"] = f"{g['d']:+d}  ({g['d'] / m.ips:+.2f} s)".replace(".", ",")


# ---------------------------------------------------------------- à la fin
def _double(k):
    T().pick(bpy.context, [k])
    x = commands.copy_whole(bpy.context)[0]
    from . import dossier
    return dossier.ctl(x) if isinstance(x, bpy.types.Collection) else x


def deplace(i, cles, d, dp=0, son=False, copie=False):
    """Des plans de ce montage vont ailleurs, ou des copies d'eux ; elles sont alors choisies"""
    s = M.montre(bpy.context, i)
    N = rg.groupe(bpy.context, s, cles, d, 0 if son else dp, dp if son else 0, _double if copie else None)
    choisit(bpy.context, i, [c for c in (M.montage(i).clip(n) for n in N) if c])
    F.fini("Copier des plans" if copie else "Déplacer des plans")


def lache(g):
    if not g["bouge"]:
        if g["k"] == "groupe":                          # un simple clic au milieu de plusieurs plans choisis : celui-là seulement
            c = M.montage(g["m"]).clip(g["cle"])
            if c and M.E["outil"] == "V":
                choisit(bpy.context, g["m"], [c])
        return
    if g["k"] == "rogne":
        g["R"].fin()
        F.fini(FAITS[g["mode"]])
    elif g["k"] == "son":
        F.fini("Volume" if g["quoi"] == "volume" else "Fondu du son")
    elif g.get("non"):
        F.dis("Cette piste est verrouillée.")
    elif g["d"] or g["dp"]:
        deplace(g["m"], [q[0] for q in g["L"]], g["d"], g["dp"], g["son"], g["copie"])


def renonce(g):
    if g["k"] == "rogne" and g["R"]:
        g["R"].renonce()
    elif g["k"] == "son":
        edit_son.renonce(g)


def encadre(g):
    """Les plans qui touchent le cadre tracé dans le montage ouvert"""
    i = grand()
    m, L = M.montage(i), M.place(er.mesure(), i)
    r = min(g["x0"], g["x"]), min(g["y0"], g["y"]), abs(g["x"] - g["x0"]), abs(g["y"] - g["y0"])
    C = [c for c in libres(i) for b in [L.boite(c)] if b[0] < r[0] + r[2] and b[0] + b[2] > r[0] and b[1] < r[1] + r[3] and b[1] + b[3] > r[1]]
    M.E["trou"] = None
    choisit(bpy.context, i, [c for j, c in M.clips_choisis() if j == i and c not in C] + C)
