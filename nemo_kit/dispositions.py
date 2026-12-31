"""Une disposition, sous forme de données. Que du calcul, rien de Blender.
{"G": {groupe: [[onglet, [volets]]]}, "hidden": [volets cachés], "bar": côté de la barre d'outils, "arbre": les zones de la fenêtre principale (dispo_arbre), "fen": [{"id", "a": arbre, "r": place}] des fenêtres détachées,
 "devant": {groupe: onglet}, "plies": [volets repliés], "boite": [largeur, hauteur] de la fenêtre en points d'interface, "souvenir": {zone fermée: l'arbre d'avant}, "retour": {groupe détaché: [groupe d'origine, rang]}}
Un groupe est une zone de volets : « L » et « R » d'origine, puis « G1 », « G2 »… Un groupe absent des arbres est fermé ; ses volets ne sont pas perdus, le menu Fenêtre les liste tous."""
import copy
from . import dispo_arbre as arbre

START = {"L": [["Projet", ["AK_PT_project"]], ["Assets", ["AK_PT_assets"]], ["Effets", ["AK_PT_controls"]]],
         "R": [["Outils", ["AK_PT_tools"]], ["Brosses", ["AK_PT_brosses_volet"]], ["Planche", ["AK_PT_pelure", "AK_PT_planche", "AK_PT_bouches"]], ["Shapper", ["AK_PT_rig"]], ["Suivi", ["AK_PT_track"]], ["Rendu", ["AK_PT_queue"]], ["Boutons", ["AK_PT_kbar"]],
               ["Propriétés", ["AK_PT_selected", "AK_PT_jeu", "AK_PT_masques", "AK_PT_expose", "AK_PT_tween", "AK_PT_tremble", "AK_PT_align", "AK_PT_text", "AK_PT_presets", "AK_PT_layers", "AK_PT_comp"]],
               ["Préréglages", ["AK_PT_prereglages"]], ["Modèles", ["AK_PT_modeles"]], ["Scripts", ["AK_PT_scripts_open", "AK_PT_scripts"]], ["Texte", ["AK_PT_text_presets", "AK_PT_boite", "AK_PT_animators"]]]}
HAUT, BAS = [300, 1160, 308], [1440, 345]
EDIT = {"AK_PT_assets"}                                # les volets qui n'existent que dans Edit
absents = set(EDIT)                                     # ceux que le mode en cours ne montre pas : une colonne qui n'a qu'eux se ferme
ARBRE = {"d": "r", "n": [{"d": "c", "n": ["L", "VIEW", "R"], "t": HAUT}, {"d": "c", "n": ["TIME", "KEASE"], "t": BAS}], "t": [670, 374]}
SHORT = {"AK_PT_presets": "Liste d'effets", "AK_PT_text": "Caractère", "AK_PT_comp": "Compo", "AK_PT_layers": "Calques", "AK_PT_tools": "Outils", "AK_PT_controls": "Effets", "AK_PT_kbar": "Boutons", "AK_PT_queue": "Rendu"}
SUITE = {"AK_PT_pelure"}                                # un volet arrivé devant celui qui donne son identifiant à l'onglet
DISCRETS = {"AK_PT_commentaires", "AK_PT_partage", "AK_PT_feuille"}      # cachés tant qu'on ne les demande pas : menu Fenêtre, ou la recherche
noms = {}                                               # volet : le titre qu'il affiche. Rempli par docking
origine = {}                                            # volet : l'onglet que dit sa classe
fermes = []                                             # volets que leur classe veut repliés au départ


def usine():
    return {"G": copy.deepcopy(START), "hidden": [], "bar": "LEFT", "arbre": copy.deepcopy(ARBRE), "fen": [], "devant": {"L": "Projet", "R": "Propriétés"}, "plies": list(fermes), "boite": [1796, 1051], "souvenir": {}, "retour": {}}


def base(k):
    """« L#2 », une deuxième zone du même groupe, est toujours « L »"""
    return k.partition("#")[0]


def groupe(k):
    return k in ("L", "R") or k[:1] == "G" and k[1:].isdigit()


# ---------------------------------------------------------------- le fichier
def tete(L):
    """Le volet qui donne son identifiant à un onglet d'origine"""
    return next(k for k in L if k not in SUITE)


def own(k):
    return SHORT.get(k, label(k))


def recode(d, write):
    """Dans le fichier, un onglet porte l'identifiant de son volet, pas son nom : la disposition survit à un changement de langue"""
    first = {tete(L): n for L_ in START.values() for n, L in L_}
    N = {**{own(k): "=" * (own(k) != first.get(k, own(k))) + k for k in reversed(noms)}, **{n: k for k, n in first.items()}}       # « = » : le nom du volet, et non celui de l'onglet d'origine qu'il ouvre
    back = {**{"@" + k: own(k) for k in noms}, **{"@" + k: n for k, n in first.items()}, **{"@=" + k: own(k) for k in noms}}
    f = (lambda n: "@" + N[n] if n in N else n) if write else (lambda n: back.get(n, n))
    d = copy.deepcopy(d)
    for L in d["G"].values():
        for t in L:
            t[0] = f(t[0])
    d["devant"] = {g: f(n) for g, n in (d.get("devant") or {}).items()}
    return d


def ancienne(d):
    """Une disposition de la 0.8 : deux colonnes, des onglets détachés, Kease d'un côté ou de l'autre. Ses tailles n'étaient pas écrites : arbre None, on les lira à l'écran"""
    if "G" in d or not d:
        return d
    G = {s: [t[:2] for t in d.get(s) or START[s]] for s in "LR"}
    for t in d.get("F") or []:                          # un onglet détaché revient dans sa colonne
        if len(t) == 4 and t[2] in G:
            G[t[2]].insert(t[3], t[:2])
    out = {"G": G, "hidden": d.get("hidden") or [], "bar": d.get("bar") or "LEFT", "arbre": None}
    if d.get("kease") == "L":
        out["kease"] = "L"
    return out


def complete(d):
    """Donne un arbre à une disposition de la 0.8 qu'on n'a pas pu lire à l'écran"""
    if d.get("arbre") is None:
        d["arbre"] = arbre.echange(ARBRE, "TIME", "KEASE") if d.get("kease") == "L" else copy.deepcopy(ARBRE)
        d["arbre"]["n"][1]["t"] = BAS[::-1] if d.get("kease") == "L" else BAS[:]
    return d


def tidy(d):
    """Une disposition toujours complète : ce qui n'existe plus s'en va, un volet nouveau rejoint son onglet d'origine"""
    d = {**usine(), "arbre": None, **copy.deepcopy(d)} if d else usine()
    seen = set()

    def keep(L):
        out = [k for k in L if isinstance(k, str) and k in noms and k not in seen]
        seen.update(out)
        return out
    d["hidden"] = keep(d["hidden"])
    G = {g: [[t[0], q] for t in L if (q := keep(t[1]))] for g, L in d["G"].items() if groupe(g)}
    d["G"] = G = {"L": [], "R": [], **G}
    for s in START:
        rang = [n for n, _L in START[s]]
        for name, L in START[s]:
            for i, k in enumerate(L):
                if k in noms and k not in seen:
                    seen.add(k)
                    t = _onglet(G, name)
                    if t:
                        t[1].insert(i, k)
                    else:                               # juste après l'onglet qui le précédait
                        before = [j for j, t in enumerate(G[s]) if t[0] in rang[:rang.index(name)]]
                        G[s].insert(max(before, default=-1) + 1, [name, [k]])
    d["hidden"] += [k for k in noms if k in DISCRETS and k not in seen]
    seen |= DISCRETS
    for k in noms:                                      # un volet que cette table ne connaît pas encore
        if k not in seen:
            t = _onglet(G, origine[k])
            t[1].append(k) if t else G["R"].append([origine[k], [k]])
    d["bar"] = d["bar"] if d["bar"] in {"LEFT", "RIGHT", "TOP"} else "LEFT"
    d["devant"] = {g: n for g, n in d["devant"].items() if any(t[0] == n for t in G.get(g, ()))}
    _elague(d)
    return d


def _onglet(G, name):
    return next((t for L in G.values() for t in L if t[0] == name), None)


def _elague(d):
    """Les arbres ne montrent que ce qui existe, une fois ; la compo et la timeline sont toujours ouvertes quelque part, et la principale n'est jamais vide"""
    G = d["G"]
    d["retour"] = {k: v for k, v in d["retour"].items() if (k in G or k in d["hidden"]) and v[0] in G}
    attendus = {v[0] for k, v in d["retour"].items() if k in d["hidden"]}        # un groupe dont tous les volets sont cachés garde sa place
    for g in [g for g, L in G.items() if not L and g not in "LR" and g not in attendus]:
        del G[g]
    d["retour"] = {k: v for k, v in d["retour"].items() if (k in G or k in d["hidden"]) and v[0] in G}
    vus = set()

    def bon(k):
        q = base(k)
        ok = any(p not in absents for t in G.get(q, ()) for p in t[1]) if groupe(q) else True
        if ok and "#" not in k:
            if k in vus:
                return False
            vus.add(k)
        return ok
    if d["arbre"] is not None:
        d["arbre"] = _sans(d, d["arbre"], bon)
        lu = True
    else:
        lu = False                                      # pas encore lu à l'écran
        vus |= {"VIEW", "TIME"}
    d["fen"] = [f for f in ({**f, "a": _sans({"souvenir": {}}, f["a"], bon)} for f in d["fen"]) if f["a"] is not None]
    if lu and d["arbre"] is None and d["fen"]:
        d["arbre"] = d["fen"].pop(0)["a"]
    for k, cote, t in (("VIEW", "haut", 600), ("TIME", "bas", 374)):
        if k not in vus:
            d["arbre"] = arbre.pose(d["arbre"], k, None, cote, t, d["boite"])
    d["souvenir"] = {k: n for k, n in d["souvenir"].items() if not groupe(k) or k in G}


def _sans(d, n, bon):
    L = arbre.feuilles(n)
    out = [k for k in L if bon(k)]
    for k in L:
        if k not in out:
            d["souvenir"][k] = n
    return arbre.restreint(n, set(out))


# ---------------------------------------------------------------- volets et onglets
def tabs(d):
    """(groupe, onglet) de toute la disposition"""
    return [(g, t) for g, L in d["G"].items() for t in L]


def find(d, k):
    """(groupe, onglet, rang) d'un volet, ou None"""
    return next(((g, t, t[1].index(k)) for g, t in tabs(d) if k in t[1]), None)


def label(k):
    return noms[k]


def fresh(d, k):
    """Le nom d'un onglet à lui tout seul"""
    n, used, i = own(k), {t[0] for _s, t in tabs(d)}, 2
    out = n
    while out in used:
        out, i = f"{n} {i}", i + 1
    return out


def take(d, k):
    """Retire un volet de sa place"""
    for g, t in tabs(d):
        if k in t[1]:
            t[1].remove(k)
            if not t[1]:
                d["G"][g].remove(t)
    if k in d["hidden"]:
        d["hidden"].remove(k)


def put(d, k, g, tab=None, at=None):
    """Pose un volet : dans un onglet au rang donné, ou dans son propre onglet"""
    old = find(d, k)
    if tab and old and old[1][0] == tab and at is not None and old[2] < at:
        at -= 1
    alone = old and len(old[1][1]) == 1 and old[1][0]
    take(d, k)
    t = next((t for t in d["G"][g] if t[0] == tab), None) if tab else None
    if t is None:
        t = [alone or fresh(d, k), []]
        d["G"][g].append(t)
    t[1].insert(len(t[1]) if at is None else at, k)
    return t[0]


def cache(d, k):
    """Cache un volet, en retenant sa place"""
    g, t, i = find(d, k)
    place = [g, t[0], i, d["G"][g].index(t)]
    take(d, k)
    d["retour"][k] = place
    d["hidden"].append(k)


def ramene(d, k):
    """Rend sa place à un volet caché : son onglet s'il existe encore, sinon le même, refait dans son groupe"""
    g, tab, i, j = d["retour"].pop(k, None) or (None, None, 0, 0)
    q = next(((g2, t) for g2, t in tabs(d) if t[0] == tab), None)
    if k in d["hidden"]:
        d["hidden"].remove(k)                           # sans place connue, tidy le remettra dans son onglet d'origine
    if q:
        q[1][1].insert(min(i, len(q[1][1])), k)
    elif g in d["G"]:
        d["G"][g].insert(min(j, len(d["G"][g])), [tab, [k]])
    elif k in DISCRETS:
        d["G"]["R"].append([own(k), [k]])


def neuf(d):
    """Un nom de groupe libre"""
    i = 1
    while f"G{i}" in d["G"]:
        i += 1
    d["G"][f"G{i}"] = []
    return f"G{i}"


# ---------------------------------------------------------------- zones ouvertes et fermées
def ou(d, k):
    """Où se voit une zone : « » dans la fenêtre principale, le nom de sa fenêtre, ou None si elle est fermée"""
    if d["arbre"] is not None and k in arbre.feuilles(d["arbre"]):
        return ""
    return next((f["id"] for f in d["fen"] if k in arbre.feuilles(f["a"])), None)


def fenetre(d, nom):
    return next((f for f in d["fen"] if f["id"] == nom), None)


def ferme(d, k):
    """Referme une zone, où qu'elle soit, en retenant sa place dans la principale"""
    w = ou(d, k)
    if w == "":
        d["souvenir"][k] = d["arbre"]
        d["arbre"] = arbre.ote(d["arbre"], k)
    elif w:
        f = fenetre(d, w)
        f["a"] = arbre.ote(f["a"], k)
        d["fen"] = [f for f in d["fen"] if f["a"] is not None]


def ouvre(d, k):
    """Rouvre une zone dans la fenêtre principale, à la place qu'elle avait"""
    if ou(d, k) == "":
        return
    ferme(d, k)
    cote, t = {"L": ("gauche", 300), "R": ("droite", 308), "KEASE": ("droite", 345), "VIEW": ("haut", 600), "TIME": ("bas", 374)}.get(k, ("droite", 300))
    if k == "KEASE" and k not in d["souvenir"]:
        d["arbre"] = arbre.pose(d["arbre"], k, ["TIME"], cote, t, d["boite"])
    else:
        d["arbre"] = arbre.remet(d["arbre"], d["souvenir"].get(k) or ARBRE, k, cote, t, d["boite"])
    d["souvenir"].pop(k, None)


def rend(d, g):
    """Un groupe détaché rend ses onglets au groupe d'où ils viennent"""
    de, rang = d["retour"].pop(g, None) or ["R", 99]
    if de not in d["G"] or de != g and ou(d, de) is None:
        de = next((q for q in ("R", "L", *d["G"]) if q != g and d["G"].get(q) and ou(d, q) == ""), "R")
    if de == g:
        return ouvre(d, g)
    L = d["G"][g]
    d["G"][de][rang:rang] = L
    d["G"][g] = []
    return ferme(d, g)


def dans_ecran(r, ecrans, mini=(160, 120)):
    """La place d'une fenêtre ramenée dans l'un des écrans branchés aujourd'hui"""
    if not r or not ecrans:
        return r
    x, y, w, h = r

    def commun(e):
        return max(0, min(x + w, e[0] + e[2]) - max(x, e[0])) * max(0, min(y + h, e[1] + e[3]) - max(y, e[1]))
    e = max(ecrans, key=commun) if any(map(commun, ecrans)) else ecrans[0]
    w, h = min(max(w, mini[0]), e[2]), min(max(h, mini[1]), e[3])
    return [min(max(x, e[0]), e[0] + e[2] - w), min(max(y, e[1]), e[1] + e[3] - h), w, h]
