"""L'aperçu sur le disque, sans Blender : ranger, relire, abîmé, trop plein, trop vieux, deux Blender à la fois. python3 tests/t_apercu_disque.py"""
import os, sys, tempfile, time, glob
import numpy as np
try: from bl_ext.user_default.nemo_kit import apercu_disque as AD, apercu_place as PL
except ImportError: sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nemo_kit")); import types; q = types.ModuleType("nk"); q.__path__ = [sys.path[0]]; sys.modules["nk"] = q; from nk import apercu_disque as AD, apercu_place as PL
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
D, T, rng = os.path.join(tempfile.mkdtemp(), "cache"), (160, 90), np.random.default_rng(3)
def neuf(limite=AD.GO, marge=0): d = AD.Disque(D, limite, marge); d.debut.result(); return d
def attend(d): d.ecrit.submit(int).result()
def egal(x, a): return x is not None and x[1] and (np.rint(x[0] * 255) == a).all()
A = {("%02x" % i) * 16: rng.integers(0, 256, (90, 160, 4), np.uint8) for i in range(20)}; K = list(A)
d = neuf(); ok("rien au départ", d.prend(K[0], T) is None and d.total == 0)
for k in K: d.range(k, T, A[k])
attend(d); vrai = lambda: sum(os.path.getsize(p) for p in glob.glob(D + "/*/*" + AD.FIN)); ok("rangées", len(d.images) == 20 and d.total == vrai(), (d.total, vrai()))
ok("relues au point près", all(egal(d.prend(k, T), A[k]) for k in K)); x = d.prend(K[0], (80, 45)); ok("à une autre taille : un brouillon", x[0].shape == (45, 80, 4) and not x[1]); ok("bien trop petite : rien", d.prend(K[0], (1920, 1080)) is None)
d.ferme(); d = neuf(); ok("retrouvées à la réouverture", len(d.images) == 20 and egal(d.prend(K[7], T), A[K[7]]))
p = d._chemin(K[3], T); s = bytearray(open(p, "rb").read()); s[-9] ^= 255; open(p, "wb").write(s); ok("abîmée : refusée et effacée", d.prend(K[3], T) is None and not os.path.exists(p) and not d.a(K[3]))
open(d._chemin(K[4], T), "wb").close(); ok("vide : refusée", d.prend(K[4], T) is None); os.remove(d._chemin(K[5], T)); ok("effacée par un autre Blender : rien, sans erreur", d.prend(K[5], T) is None)
etranger = os.path.join(D, "ab", "photo.png"); os.makedirs(os.path.dirname(etranger), exist_ok=True); open(etranger, "wb").write(b"x" * 99)
t = time.time()
for i, k in enumerate(K):
    if os.path.exists(d._chemin(k, T)): os.utime(d._chemin(k, T), (t - 1000 + i,) * 2)
d.prend(K[0], T); une = os.path.getsize(d._chemin(K[0], T)); d.regle(une * 6); attend(d)
ok("sous la limite", 0 < vrai() <= une * 6 and d.total == vrai(), (vrai(), une * 6)); ok("celle qui vient de servir reste, les anciennes partent", d.a(K[0]) and d.a(K[19]) and not d.a(K[1]), [K.index(k) for k in d.images])
for k in K[1:15]: d.range(k, T, A[k]); attend(d)
attend(d); ok("toujours sous la limite en rangeant", vrai() <= une * 6, vrai() / une); ok("la dernière rangée reste", d.a(K[14]))
os.utime(d._chemin(K[14], T), (t - 40 * 86400,) * 2); d.ferme(); d = neuf(une * 6); ok("oubliée depuis un mois : partie", not d.a(K[14]) and len(d.images) > 0)
e = neuf(une * 6); L = list(d.images); e.jette_noms(L[:1]); attend(e); ok("jetée ailleurs", d.prend(L[0], T) is None); e.ferme()
d.ferme(); d = neuf(AD.GO, 1 << 60); ok("disque presque plein : on lui rend tout", vrai() == 0 and d.plein and not d.libre()); d.ferme()
d = neuf(); [d.range(k, T, A[k]) for k in K[:5]]; attend(d); n = d.vide(); ok("vidé", n > 0 and vrai() == 0 and d.total == 0 and not d.images, n); ok("ce qui n'est pas à nous reste", os.path.exists(etranger)); d.ferme()
f = os.path.join(D, "fichier"); open(f, "w").close(); d = AD.Disque(f, AD.GO, 0); d.debut.result(); d.range(K[0], T, A[K[0]]); attend(d); ok("dossier impossible : l'aperçu s'en passe", d.prend(K[0], T) is None and not d.a(K[0])); d.ferme()
G = PL.GO; ok("mémoire choisie", [PL.part_memoire(n * G, p) // G for n, p in ((8, True), (36, True), (128, True), (8, False), (64, False))] == [2, 9, 16, 1, 2]); ok("disque choisi", [PL.part_disque(n * G) // G for n in (0, 256, 4000)] == [1, 25, 50])
ok("mémoire de cette machine", PL.memoire() > G, PL.memoire() / G); ok("notre dossier à nous", PL.dossier("/x") == os.path.join("/x", PL.SOUS) and PL.dossier().endswith(PL.SOUS)); print("FIN", flush=True)
