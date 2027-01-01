"""Un rendu à plusieurs machines, sans machine : dans n'importe quel désordre, une image n'est jamais confiée à deux machines à la fois, ni recalculée une fois reçue ; et ce qui n'est pas l'image attendue est refusé"""
import sys, os, random, struct, zlib; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import rendu_partage_images as I, rendu_partage_plan as P
faute, fait_en = [], []
for g in range(1500):
    h = random.Random(g); a = h.randint(-9, 9); n = h.randint(0, 90); p = P.Plan(a, a + n - 1); t, donnees = 0, {}
    while not p.fini():
        t += 1; m = h.randint(0, 5); k = h.random()
        if k < .4 and p.faim(m): q = p.confie(m, 6, t); faute += [("déjà faite", q)] if q and any(f in donnees for f in range(q[0], q[1] + 1)) else []
        elif k < .93:
            for f in ([h.randint(a - 2, a + n + 2)] if k < .6 else sorted(p.tient.get(m, ()))[:2]):
                du = p.attendue(m, f)
                if p.recue(m, f, t) != du: faute.append(("comptée à tort", f))
                if du and f in donnees: faute.append(("deux fois", f))
                if du: donnees[f] = m
        elif k > .97: p.lache(m, [f for f in p.tient.get(m, ()) if h.random() < .3])
        S = [f for x, y in p.libres for f in range(x, y + 1)] + [f for v in p.tient.values() for f in v] + list(p.par)
        if not len(S) == len(set(S)) == p.total: faute.append(("perdue ou en double", g, t))
        if t > 20000: faute.append(("sans fin", g)); break
    if p.par != donnees: faute.append(("qui a fait quoi", g))
ok("1500 rendus au hasard : jamais une image pour deux machines, aucune perdue", not faute, faute[:4])
p = P.Plan(0, 99); q = p.confie("a", 2, 0); ok("des images qui se suivent, pas une sur deux", q == (0, 2) and p.confie("b", 2, 0) == (3, 5), q)
for f in (0, 1): p.recue("a", f, f + 1)
ok("qui s'en va garde ce qu'il a donné", p.lache("a") == 1 and p.par == {0: "a", 1: "a"} and p.libres[0] == (2, 2) and not p.recue("a", 2, 9), (p.par, p.libres))
for f in (3, 4, 5): p.recue("b", f, (f - 2) * .1)
q = p.confie("b", 1, 1); ok("le trou se bouche d'abord", q == (2, 2), q); q = p.confie("b", 1, 1); ok("rapide, il en reçoit davantage", q[1] - q[0] > 30, q)
p = P.Plan(0, 9); p.confie("a", 1, 0); ok("qui s'en va : une image arrivée, encore à vérifier, n'est pas confiée à un autre", p.lache("a", [1, 7]) == 2 and p.confie("b", 1, 0) == (0, 0) and p.recue("a", 1, 5) and p.par == {1: "a"}, (p.par, p.tient, p.libres))
p.confie("a", 1, 9); p.recue("a", 2, 10); ok("  et sa vitesse n'en est pas faussée", p.temps["a"] == 1, p.temps)
from concurrent.futures import Future
from bl_ext.user_default.nemo_kit import rendu_partage as RP
def jugee(e=None): q = Future(); q.set_exception(e) if e else q.set_result(None); return q
def sert(etat, *J):
    """Une machine « a » qui a envoyé ces images, et ce qu'il en reste une fois vérifiées"""
    l = RP.Commun.__new__(RP.Commun); l.plan = P.Plan(0, 9); l.s, l.gens = None, {"a": {"etat": "pret"}}; l.plan.confie("a", 1, 0); l.examen = {f: ("a", 1.0, jugee(e)) for f, e in enumerate(J)}
    if etat: l._renvoie("a", etat)
    l._examinees(); return l
M = I.Mauvaise("non"); l = sert("", M, M, None); ok("deux images refusées d'un coup : la machine ne sert plus, tout est à refaire", l.gens["a"]["etat"] == "refus" and not l.plan.par and l.plan.reste() == 10 and not l.examen, (l.gens, l.plan.par, l.plan.libres))
l = sert("parti", None, None); ok("elle part : ses images arrivées comptent une fois vérifiées", sorted(l.plan.par) == [0, 1] and l.plan.reste() == 8, (l.plan.par, l.plan.libres))
l = sert("parti", None, M); ok("  une mauvaise est quand même à refaire", sorted(l.plan.par) == [0] and l.plan.reste() == 9 and not l.plan.tient.get("a"), (l.plan.par, l.plan.libres, l.plan.tient))
def png(w=8, h=4, bits=8, sorte=6, plus=b"", points=None):
    L = [(b"IHDR", struct.pack(">IIBBBBB", w, h, bits, sorte, 0, 0, 0)), (b"tEXt", b"File\0/maison/secret"), (b"gAMA", struct.pack(">I", 45455)), (b"IDAT", zlib.compress(points if points is not None else (b"\1" + bytes(w * 4)) * h)), (b"IEND", b"")]
    return I.SIGNE + b"".join(struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d)) for t, d in L) + plus
def refuse(b, k="PNG8", w=8, h=4):
    try: I.verifie(b, k, w, h)
    except I.Mauvaise: return True
    except Exception as e: return repr(e)
    return False
b = I.verifie(png(plus=b"du code"), "PNG8", 8, 4); ok("un PNG gardé n'a plus que ses points et ses couleurs", b"secret" not in b and b"code" not in b and b"gAMA" in b and not refuse(b), b); ok("pour un film, pas même ses couleurs", b"gAMA" not in I.verifie(png(), "PNG8", 8, 4, True))
R = {"vide": b"", "du texte": b"import os", "trop court": png()[:-30], "un octet changé": png()[:60] + b"\xff" + png()[61:], "autre taille": png(9), "autre profondeur": png(bits=16), "sans transparence": png(sorte=2), "points en trop": png(points=bytes(9999)), "points qui manquent": png(points=bytes(9)), "une bombe": png(points=bytes(2 ** 26)), "filtre inconnu": png(points=(b"\x09" + bytes(32)) * 4)}
R = {k: refuse(v) for k, v in R.items()}; ok("tout le reste est refusé", all(v is True for v in R.values()), R)
R = {k: [refuse(v, k) for v in (b"", b"\x76\x2f\x31\x01", b"II*\0" + b"\xff" * 8, b"\xff\xd8\xff\xe0\xff\xff" + bytes(20) + b"\xff\xd9", b"\xff\xd8\xff\xd9", png(), os.urandom(200))] for k in ("EXR16", "EXR32", "TIFF16", "JPEG")}; ok("dans les autres formats aussi", all(v is True for L in R.values() for v in L), R)
B, im = bpy.data.images.new("x", 8, 4, float_buffer=True), sc.render.image_settings
from bl_ext.user_default.nemo_kit import export_images as X
for k in (*X.SORTES, *X.PASSAGE):
    X.regle(im, k); f = os.path.join(OUT, "x" + k); B.save_render(f, scene=sc); d = open(f, "rb").read(); r = (refuse(d, k), refuse(d, k, 9)); ok(f"une vraie image de Blender passe : {k}", r == (False, True), r)
ok("les numéros comme Blender", [I.numero(n) for n in (0, 7, 12345, -3)] == ["0000", "0007", "12345", "-0003"]); ok("les trous", P.trous(1, 9, {1, 4, 5}) == [(2, 3), (6, 9)])
print("FIN")
