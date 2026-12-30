"""Lire et écrire une feuille d'exposition au format .xdts, que s'échangent les logiciels d'animation dessinée : une ligne de titre, puis du JSON.
Chaque colonne ne dit que ses changements : « à partir de l'image 4, le dessin 2 », jusqu'à la ligne suivante. Rien de Blender ici."""
import json

TITRE = "exchangeDigitalTimeSheet Save Data"
VERSION = 5                                             # celle que tous les logiciels lisent
CASES, VOIX = 0, 3                                      # les champs du format : les dessins, les dialogues
VIDE, INTER, INTER2, SUITE = "SYMBOL_NULL_CELL", "SYMBOL_TICK_1", "SYMBOL_TICK_2", "SYMBOL_HYPHEN"


def _piste(n, L):
    return {"frames": [{"data": [{"id": 0, "values": list(v)}], "frame": f} for f, v in L], "trackNo": n}


def ecrit(nom, duree, colonnes, notes=None):
    """colonnes : [(nom, [(image, numéro, « » pour vide, None pour un intermédiaire)])], de dessous à dessus ; notes : {image: texte}. Les images partent de 0"""
    out, titres = [], []
    P = []
    for i, (_n, L) in enumerate(colonnes):
        L = [(f, (INTER if t is None else t or VIDE,)) for f, t in L if f < duree]
        if not L or L[0][0] > 0:
            L.insert(0, (0, (VIDE,)))
        P.append(_piste(i, [*L, (duree, (VIDE,))]))     # la fin de la feuille se dit par une case vide
    out.append({"fieldId": CASES, "tracks": P})
    titres.append({"fieldId": CASES, "names": [n for n, _L in colonnes]})
    N = sorted((f, t) for f, t in (notes or {}).items() if 0 <= f < duree)
    if N:
        L = []
        for (f, t), g in zip(N, [*[f for f, _t in N[1:]], duree]):
            L += [(f, ("", t))] + ([(f + 1, (VIDE,))] if f + 1 < g or g == duree else [])
        out.append({"fieldId": VOIX, "tracks": [_piste(0, L)]})
        titres.append({"fieldId": VOIX, "names": ["S1"]})
    d = {"timeTables": [{"duration": duree, "fields": out, "name": nom, "timeTableHeaders": titres}], "version": VERSION, "header": {"cut": "1", "scene": "1"}}
    return TITRE + "\n" + json.dumps(d, ensure_ascii=False, separators=(",", ":"))


def _changes(piste):
    """[(image, valeurs)] d'une colonne, dans l'ordre"""
    L = []
    for q in piste.get("frames", ()):
        v = next((d.get("values") or [] for d in q.get("data", ()) if d.get("id", 0) == 0), None)
        if v and str(v[0]) != SUITE:
            L.append((int(q["frame"]), [str(x) for x in v]))
    return sorted(L, key=lambda q: q[0])


def lit(texte):
    """→ (nom, durée, [(nom de colonne, [(image, numéro ou « »)])], {image: note}). ValueError si ce n'est pas une feuille .xdts"""
    tete, _n, corps = texte.lstrip("\ufeff").partition("\n")
    if not tete.startswith("exchangeDigitalTimeSheet"):
        raise ValueError
    try:
        t = json.loads(corps)["timeTables"][0]
        duree = max(1, int(t["duration"]))
        noms = {q["fieldId"]: list(q.get("names", ())) for q in t.get("timeTableHeaders", ())}
        colonnes, notes = [], {}
        for champ in t.get("fields", ()):
            if champ["fieldId"] not in (CASES, VOIX):
                continue
            for p in sorted(champ.get("tracks", ()), key=lambda p: p["trackNo"]):
                n, L = p["trackNo"], [(f, v) for f, v in _changes(p) if 0 <= f < duree]
                if champ["fieldId"] == CASES:
                    N = noms.get(CASES, [])
                    colonnes.append((str(N[n]) if n < len(N) and N[n] else str(n + 1), _dessins(L)))
                    continue
                for f, v in L:
                    s = " : ".join(x for x in v if x.strip() and not x.startswith("SYMBOL_"))
                    if s:
                        notes[f] = f"{notes[f]} / {s}" if f in notes else s
    except (KeyError, IndexError, TypeError, AttributeError, json.JSONDecodeError) as e:
        raise ValueError from e
    return str(t.get("name", "")), duree, colonnes, notes


def _dessins(L):
    """Les marques d'intermédiaire n'ont pas de dessin à elles : celui d'avant reste. Une case vide de plus ne change rien"""
    out = []
    for f, v in L:
        if v[0] in (INTER, INTER2):
            continue
        t = "" if v[0].startswith("SYMBOL_") else v[0].strip()
        if (out[-1][1] if out else "") != t:
            out.append((f, t))
    return out
