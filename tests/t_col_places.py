"""Places, largeurs et ordre des colonnes : le calcul, et le fichier de réglage. Sans fenêtre."""
import json, os, random, sys; sys.path.insert(0, os.environ["AK_TESTS"])
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
from bl_ext.user_default.nemo_kit import col_places as P, columns, fichiers, tl_colonnes as K
U = lambda s: (lambda n: round(n * s))
def suite(S, w): return S[0][1] == 0 and S[-1][2] == w and all(a[2] == b[1] for a, b in zip(S, S[1:])) and all(b >= a for _k, a, b in S)
random.seed(4); faux, partis, serre, ecart, bords = [], [], [], [], []
for _ in range(6000):
    u, w = U(random.choice((1, 1.25, 1.5, 2))), 0
    w = u(random.randint(200, 1300)); cache = {k for k in P.ORDER if random.random() < .35}; nom = random.choice((129, 112, 96))
    choix = P.tidy({k: random.randint(10, 500) for k in P.LEAST if random.random() < .6}); ordre = P.sort(random.sample(P.ORDER, len(P.ORDER)))
    S = P.slots(w, u, cache, choix, ordre, 129, nom); D = P.slots(w, u, cache, {}, ordre, 129, nom)
    if not suite(S, w): faux.append((w, S))
    if [q[0] for q in S] != [q[0] for q in D]: partis.append((w, choix))                       # une largeur choisie ne cache rien
    if S[0][2] < min(D[0][2], u(nom + 60)): serre.append((w, S[0], D[0]))
    L = {"NAME": min(S[0][2], u(nom + 60)), **{k: min(b - a, u(P.LEAST[k])) for k, a, b in S if k in P.LEAST}}
    for n, x in P.borders(S):
        d = random.randint(-400, 400); Z = P.pull(S, n, d, L); place = sum(Z[q[0]] for q in S[:n + 1])
        if sum(Z.values()) != w or any(Z[k] < L[k] for k in L) or d > 0 and not x <= place <= x + d or d < 0 and not x + d <= place <= x: ecart.append((n, d, x, place, Z))
        if any(Z[k] != b - a for k, a, b in S if k in P.FIXED): bords.append((n, Z))
ok("6000 réglages au hasard : les colonnes se touchent, du nom au bord", not faux, faux[:1]); ok("une largeur choisie ne fait jamais disparaître une colonne", not partis, partis[:1])
ok("le nom garde sa place", not serre, serre[:1]); ok("un bord tiré suit la souris, rien ne passe sous sa plus petite largeur", not ecart, ecart[:1]); ok("les icônes gardent leur taille", not bords, bords[:1])
S = P.slots(800, U(1), set(P.TIMES), {}, P.ORDER, 129, 129); L = {"NAME": 189, **{k: P.LEAST[k] for k in ("MODE", "MATTE", "PARENT")}}; at = {k: b - a for k, a, b in S}
n = [q[0] for q in S].index("MODE"); Z = P.pull(S, n, 30, L); ok("bord droit de Mode vers la droite : Mode gagne, Cache rend", (Z["MODE"], Z["MATTE"], Z["PARENT"], Z["NAME"]) == (at["MODE"] + 30, at["MATTE"] - 30, at["PARENT"], at["NAME"]), Z)
Z = P.pull(S, n, 500, L); ok("trop loin : Cache puis Parent s'arrêtent à leur plus petite largeur", Z["MATTE"] == P.LEAST["MATTE"] and Z["PARENT"] == P.LEAST["PARENT"] and Z["NAME"] == at["NAME"], Z)
Z = P.fit(S, "PARENT", 200, L); ok("ajuster Parent : la place vient du nom", (Z["PARENT"], Z["MATTE"], Z["NAME"]) == (200, at["MATTE"], at["NAME"] - 200 + at["PARENT"]), Z)
Z = P.fit(S, "NAME", 100, L); ok("nom plus court que sa colonne : elle garde ce qui reste", Z == at, Z)
O = P.sort(["PARENT", "bidon", "MODE", "PARENT"]); ok("ordre lu : l'inconnu s'en va, ce qui manque revient", sorted(O) == sorted(P.ORDER) and O.index("PARENT") < O.index("MODE"), O)
m = {k: (a + b) / 2 for k, a, b in S}; O, _x = P.moved(list(P.ORDER), S, "PARENT", m["MODE"] - 5); ok("lâcher Parent avant Mode", O.index("PARENT") + 1 == O.index("MODE"), O)
O, x = P.moved(list(P.ORDER), S, "MODE", m["MODE"] + 3); ok("lâcher un titre sur place ne change rien", O == list(P.ORDER) and x is None)
L = {w: P.slots(w, U(1), set(P.TIMES), {}, P.ORDER, 129, 129) for w in (200, 260, 300)}; ok("liste neuve de 200 points : le nom garde toute la place", [q[0] for q in L[200]] == ["NAME"], L[200])
ok("… et Parent ne vient que s'il laisse le nom se lire", [q[0] for q in L[260]] == ["NAME"] and [q[0] for q in L[300]] == ["NAME", "PARENT"] and L[300][0][2] >= 129 + 60, L)
# le fichier de réglage : ceux d'avant, ceux d'après, et les abîmés
def ecrit(d): p = fichiers.store(K.FILE, None)[0]; open(p, "w").write(d if isinstance(d, str) else json.dumps(d)); K.load(); return K.lire()
usine = {"masquees": sorted(P.TIMES), "largeurs": {}, "ordre": list(P.ORDER)}
ok("un fichier d'avant les largeurs se lit", ecrit({"masquees": ["MODE", "IN"]}) == {**usine, "masquees": ["IN", "MODE"]}, K.lire())
r = ecrit({"masquees": ["MODE", "AILLEURS"], "largeurs": {"PARENT": 180, "MATTE": -3, "NOM": 9, "DUR": "x", "MODE": 5, "IN": True}, "ordre": ["PARENT", 3, None]}); ok("un fichier abîmé garde ce qui se lit", r["masquees"] == ["MODE"] and r["largeurs"] == {"MODE": P.LEAST["MODE"], "PARENT": 180} and sorted(r["ordre"]) == sorted(P.ORDER), r)
a = K.lire(); columns.poser({"masquees": list(P.TIMES)}); ok("« Colonnes d'origine » remet largeurs et ordre", K.lire() == usine, K.lire()); columns.poser(a); K.load(); ok("lire puis poser rend le même réglage, gardé sur le disque", K.lire() == a, K.lire())
ok("un réglage qui n'en est pas un est refusé", columns.poser(None) is False and columns.poser({"largeurs": {}}) is False and K.lire() == a); columns.poser({"masquees": list(P.TIMES)}); print("FIN")
