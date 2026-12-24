"""Le lecteur de .riv sans Blender : ce qu'il lit, ce qu'il dessine, et ce que changent le cadrage, le fond, l'instance, la boucle et la souris. `python3 tests/lecteur_seul.py` ; NEMO_RIVE pour en essayer un autre"""
import ctypes, importlib.util, os, sys, tempfile
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import riv_neuf
s = importlib.util.spec_from_file_location("rive_moteur", os.path.join(ICI, "..", "nemo_kit", "rive_moteur.py"))
M = importlib.util.module_from_spec(s); s.loader.exec_module(M)
RATES = []
ROUGE, VERT, BLEU, JAUNE, GRIS = (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255), (255, 255, 0, 255), (64, 64, 64, 255)


def ok(nom, vrai, vu=""):
    print("RESULTAT", "ok " if vrai else "ECHEC", nom, "" if vrai else vu, flush=True)
    if not vrai: RATES.append(nom)


def image(f, w=200, h=100):
    b = ctypes.create_string_buffer(w * h * 4)
    f.dessine(w, h, None, b)
    return lambda x, y: tuple(b.raw[(y * w + x) * 4:(y * w + x) * 4 + 4])


def pres(a, b, n=3): return all(abs(x - y) <= n for x, y in zip(a, b))


def milieu(px, w=200, y=68):
    """Le centre du carré qui traverse, sur une ligne que la zone jaune ne touche qu'à droite de x=120"""
    L = [x for x in range(w) if pres(px(x, y), ROUGE, 40)]
    return (L[0] + L[-1] + 1) / 2 if L else None


def essais(f):
    B = f.contenu(); b = B[0]
    ok("ce que contient le fichier", (b["name"], b["w"], b["h"]) == ("Bouton", 200, 100) and [a["name"] for a in b["animations"]] == ["Repos", "Dessus", "Cache", "Montre", "Traverse"], b)
    ok("la machine écoute la souris", [(m["name"], m["mouse"]) for m in b["machines"]] == [("Souris", True)], b["machines"])
    ok("les deux instances", b["instances"] == ["Rouge", "Bleu"], b["instances"])
    ok("les réglages de la fiche, et de la fiche dans la fiche", [q["path"] for q in b["values"]] == ["teinte"] + [f"n{n:02d}" for n in range(1, 14)] + ["Bloc/taille"], [q["path"] for q in b["values"]])
    f.joue(0, 0, 0); f.avance(.1); px = image(f)
    ok("l'image", pres(px(50, 50), ROUGE) and pres(px(150, 50), JAUNE) and pres(px(5, 5), GRIS) and pres(px(150, 10), GRIS), [px(*p) for p in ((50, 50), (150, 50), (5, 5), (150, 10))])
    f.joue(0, 0, 0, None, 1); f.avance(.1); px = image(f)
    ok("l'autre instance", pres(px(50, 50), BLEU), px(50, 50))
    ok("ses valeurs", next(q["value"] for q in f.valeurs() if q["path"] == "teinte") == 0xff0000ff, f.valeurs()[:1])
    cadre(f); boucle(f); souris(f)


def cadre(f):
    def vue(*c):
        f.joue(0, 0, 0, c); f.avance(.1); return image(f, c[0], c[1])
    px = vue(100, 100, 1, 0, 0, 1, 0)
    ok("contenir : entier, au milieu", px(50, 10)[3] == 0 and px(50, 90)[3] == 0 and pres(px(5, 30), GRIS) and pres(px(25, 50), ROUGE), [px(50, 10), px(5, 30), px(25, 50)])
    px = vue(100, 100, 1, 0, -1, 1, 0)
    ok("contenir, en haut", pres(px(25, 25), ROUGE) and px(50, 60)[3] == 0, [px(25, 25), px(50, 60)])
    px = vue(100, 100, 2, -1, 0, 1, 0)
    ok("couvrir, à gauche", pres(px(50, 50), ROUGE) and pres(px(2, 2), GRIS) and pres(px(97, 97), GRIS), [px(50, 50), px(2, 2)])
    px = vue(100, 100, 0, 0, 0, 1, 0)
    ok("étirer", pres(px(25, 50), ROUGE) and pres(px(25, 32), ROUGE) and pres(px(2, 2), GRIS), [px(25, 50), px(25, 32)])
    px = vue(300, 200, 5, 0, 0, 1, 0)
    ok("taille réelle", pres(px(100, 100), ROUGE) and px(10, 10)[3] == 0, [px(100, 100), px(10, 10)])
    px = vue(200, 100, 1, 0, 0, 1, 1)
    ok("sans son fond", px(5, 5)[3] == 0 and pres(px(50, 50), ROUGE), [px(5, 5), px(50, 50)])


def boucle(f):
    def ou(b, s):
        f.joue(0, 1, 4, None, -2, b)
        for _ in range(round(s * 60)): f.avance(1 / 60)
        return milieu(image(f))
    x = [ou(-1, .25), ou(-1, 1.25), ou(1, 1.25), ou(2, 1.6)]
    ok("une fois, comme le fichier", x[0] and abs(x[0] - 60) <= 1.5 and x[1] is not None and x[1] >= 170, x)
    ok("en boucle", x[2] and abs(x[2] - 60) <= 1.5, x)
    f.joue(0, 1, 4, None, -2); f.regle(1, "teinte", "color", 0xff0000ff); px = image(f); a = px(50, 50) if pres(px(50, 50), BLEU) else px(20, 50)
    ok("une animation seule suit les réglages du ViewModel", pres(a, BLEU), a)
    f.joue(0, 1, 0); f.avance(.1); px = image(f)
    ok("comme avant la version 2 : elle les ignore", pres(px(50, 50), VERT), px(50, 50))
    ok("aller-retour", x[3] and abs(x[3] - 84) <= 1.5, x)


def souris(f):
    f.joue(0, 0, 0, (200, 100, 1, 0, 0, 1, 0)); f.avance(.1)
    def apres(quoi, x, y):
        f.souris(quoi, x, y); f.avance(1 / 60); f.avance(1 / 60); px = image(f); return px(150, 50), px(150, 10)
    a, b, c, d = apres(0, 150, 50), apres(1, 150, 50), apres(2, 150, 50), apres(0, 20, 20)
    ok("dessus : la zone change", pres(a[0], BLEU) and pres(a[1], GRIS), a)
    ok("bouton enfoncé, puis relevé", pres(b[1], ROUGE) and pres(c[1], GRIS), (b, c))
    ok("elle sort", pres(d[0], JAUNE), d)


if __name__ == "__main__":
    if M.lib() is None: sys.exit("pas de lecteur pour cette machine")
    p = os.path.join(tempfile.mkdtemp(), "bouton é.riv")      # un accent dans le chemin : Windows
    open(p, "wb").write(riv_neuf.bouton())
    print("version", M.lib().rvn_version())
    M.a_part(M._lit, p, essais)
    sys.exit(len(RATES) and f"{len(RATES)} échecs")
