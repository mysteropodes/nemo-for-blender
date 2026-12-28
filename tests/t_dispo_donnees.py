"""Les dispositions en données : mille dépôts au hasard sans rien perdre, le fichier de la 0.8 et celui d'aujourd'hui, un fichier abîmé, un changement de langue, une fenêtre ramenée dans l'écran"""
import bpy, copy, json, random
from bl_ext.user_default.nemo_kit import dispo_arbre as A, dispo_fournies as F, dispo_gestes as G, dispositions as D, docking as K
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
TOUS = sorted(D.noms)
def volets(d): return sorted([k for _g, t in D.tabs(d) for k in t[1]] + d["hidden"])
def zones(d): return A.feuilles(d["arbre"]) + [k for f in d["fen"] for k in A.feuilles(f["a"])]
def sain(d):
    """Ce qui doit rester vrai de toute disposition ; rend ce qui ne va pas"""
    Z = zones(d); m = A.feuilles(d["arbre"])
    if volets(d) != TOUS: return "volet perdu ou en double"
    if "VIEW" not in Z or "TIME" not in Z: return "compo ou timeline perdue"
    if not m: return "fenêtre principale vide"
    if len(Z) != len(set(Z)): return "zone en double"
    if any(D.groupe(k) and not d["G"].get(k) for k in Z): return "groupe vide affiché"
    if D.tidy(d) != d: return "tidy change encore quelque chose"
    if json.loads(json.dumps(d)) != d: return "ne s'écrit pas"
    R = A.rects(d["arbre"], (0, 0, *d["boite"]), 7)
    if min(min(q[2] - q[0], q[3] - q[1]) for q in R.values()) <= 0: return "zone sans surface"
def objet(d, r):
    g, t = r.choice(D.tabs(d)); return r.choice([("volet", r.choice(t[1])), ("onglet", g, t[0]), ("zone", g), ("zone", r.choice(["VIEW", "TIME", "KEASE"]))])
def but(d, r):
    w = r.choice(["", "", *[f["id"] for f in d["fen"]]]); z = r.choice(A.feuilles(D.fenetre(d, w)["a"] if w else d["arbre"])); g = z if D.groupe(z) else None; c = r.choice(list(A.COTES))
    L = [{"do": "COTE", "zone": z, "cote": c, "fen": w}, {"do": "BORD", "cote": c, "fen": ""}, {"do": "FENETRE", "r": [10, 10, 300, 400]}]
    if g: t = r.choice(d["G"][g]); L += [{"do": "ONGLET", "zone": g, "fen": w, "rang": r.choice([None, 0, 1, 5])}, {"do": "DANS", "zone": g, "onglet": t[0], "avant": r.choice([None, *t[1]]), "apres": t[1][-1], "fen": w}]
    else: L += [{"do": "ECHANGE", "zone": z, "fen": w}]
    return r.choice(L)
def permis(q, o): return not (o["do"] == "ONGLET" and q[0] == "zone" and not D.groupe(q[1])) and not (o["do"] == "ECHANGE" and (q[0] != "zone" or D.groupe(q[1]))) and not (o["do"] == "DANS" and q[0] != "volet")
MAL, N, fait = {}, 1500, 0
for s in range(N):
    r = random.Random(s); d = D.tidy(D.usine())
    for _ in range(8):
        q, o = objet(d, r), but(d, r); n = r.random(); avant = copy.deepcopy(d)
        try:
            if n < .75: e = G.lache(d, q, o) if permis(q, o) else None
            elif n < .85: e = copy.deepcopy(d); D.cache(e, r.choice([k for _g, t in D.tabs(e) for k in t[1]]))
            elif n < .92 and d["hidden"]: e = copy.deepcopy(d); D.ramene(e, r.choice(e["hidden"]))
            else: e = copy.deepcopy(d); g = r.choice(["L", "R", "KEASE", *e["G"]]); (D.ferme if D.ou(e, g) is not None else D.ouvre if g == "KEASE" or e["G"][g] else lambda *_: None)(e, g)
            if d != avant: MAL.setdefault("la disposition de départ a changé", (s, q, o))
            if e is None: continue
            d = D.tidy(e); fait += 1; m = sain(d)
        except Exception as x: m = repr(x)
        if m: MAL.setdefault(m, (s, q, o)); break
ok(f"{fait} dépôts au hasard : rien ne se perd", not MAL, MAL)
def revient(f):
    """Fermer une zone puis la rouvrir la remet où elle était"""
    r = []
    for k in A.feuilles(f["arbre"]):
        if k in ("VIEW", "TIME"): continue
        d = D.tidy(f); D.ferme(d, k); d = D.tidy(d); D.ouvre(d, k); a, b = (A.rects(x["arbre"], (0, 0, *f["boite"]), 7) for x in (d, f))
        if set(a) != set(b) or max(abs(x - y) for q in a for x, y in zip(a[q], b[q])) > 12: r.append((k, d["arbre"], f["arbre"]))
    return r
for n, (t, f) in F.FOURNIES.items(): d = D.tidy(f()); ok(f"fournie : {t}", sain(d) is None and not revient(d), (sain(d), revient(d)))
# le fichier de la 0.8.0
VIEUX = {"now": {"L": [["@AK_PT_project", ["AK_PT_project", "AK_PT_align"]]], "R": [["@AK_PT_selected", ["AK_PT_selected"]], ["@AK_PT_controls", ["AK_PT_controls"]]], "F": [["@AK_PT_rig", ["AK_PT_rig"], "R", 1]], "hidden": ["AK_PT_layers"], "bar": "TOP", "kease": "L"},
         "saved": {"Dessin": {"L": [["@AK_PT_controls", ["AK_PT_controls"]]], "R": [["@AK_PT_project", ["AK_PT_project"]]], "F": [], "hidden": [], "bar": "RIGHT", "kease": "R"}}}
nom, C = F.classeur(copy.deepcopy(VIEUX)); d = C[nom]["la"]; g = C["Dessin"]["garde"]
ok("0.8.0 : la disposition en cours se retrouve, un onglet détaché rentre dans sa colonne", nom == "@standard" and d["arbre"] is None and D.find(d, "AK_PT_align")[0] == "L" and (lambda L: L.index("AK_PT_selected") < L.index("AK_PT_rig") < L.index("AK_PT_controls"))([k for t in d["G"]["R"] for k in t[1]]) and set(d["hidden"]) - D.DISCRETS == {"AK_PT_layers"} and d["bar"] == "TOP", d["G"])
c = D.complete(copy.deepcopy(d)); ok("0.8.0 : Kease à gauche de la timeline", c["arbre"]["n"][1]["n"] == ["KEASE", "TIME"], c["arbre"]); ok("0.8.0 : celle qui était gardée s'ouvre", sain(g) is None and D.find(g, "AK_PT_project")[0] == "R" and g["bar"] == "RIGHT", sain(g))
F_ = json.loads(json.dumps(F.fichier("Dessin", {**C, "@standard": {"la": c}}))); n2, C2 = F.classeur(F_); ok("écrit puis relu : pareil", n2 == "Dessin" and C2["Dessin"]["garde"] == g and C2["@standard"]["la"] == D.tidy(c), n2)
ok("le fichier ne dépend pas de la langue", all(t[0].startswith("@AK_PT_") for v in F_["dispositions"].values() for q in v.values() for L in q["G"].values() for t in L), F_["dispositions"]["Dessin"]["garde"]["G"])
def abime(f):
    try: F.classeur(f); return True
    except (TypeError, IndexError, KeyError, AttributeError, ValueError): return True          # docking._start repart alors de la disposition d'origine
ok("un fichier abîmé ne fait pas tomber le kit", all(map(abime, ({"version": 2}, {"version": 2, "dispositions": {"x": {"garde": {"G": 3}}}}, {"now": []}, {"now": {"L": 3}}, {"version": 2, "nom": 3, "dispositions": []}))))
E1, E2 = [0, 0, 1440, 900], [1440, 0, 1920, 1080]
ok("une fenêtre reste où elle est dans l'écran", D.dans_ecran([100, 100, 300, 400], [E1]) == [100, 100, 300, 400]); ok("l'écran de droite débranché : elle revient sur celui qui reste", D.dans_ecran([2000, 100, 300, 400], [E1]) == [1140, 100, 300, 400], D.dans_ecran([2000, 100, 300, 400], [E1]))
ok("plus grande que l'écran : elle s'y ajuste", D.dans_ecran([-50, -50, 3000, 2000], [E1]) == [0, 0, 1440, 900]); ok("à cheval : l'écran où elle est le plus", D.dans_ecran([1300, 100, 600, 400], [E1, E2]) == [1440, 100, 600, 400], D.dans_ecran([1300, 100, 600, 400], [E1, E2]))
print("FIN")
