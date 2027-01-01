"""Avec fenêtre : les ronds en haut à droite. Sans nom, une silhouette ; avec un nom, son initiale ; un clic ouvre « À plusieurs ». Une pastille quand quelqu'un frappe, puis son rond, qui part avec lui. Deux Blender"""
import os
import subprocess
import sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from ecran import ok as _ok
from bl_ext.user_default.nemo_kit import docking, ronds_personnes as RO, remarques_ui

ANA = "INVITE" not in sys.argv
D = os.path.join(OUT, "rond_duo")
prefs = remarques_ui.prefs()


def ok(n, c, i=""):
    _ok(("" if ANA else "chez l'invité : ") + n, c, i if not c else "")


def PS():
    from bl_ext.user_default.nemo_kit import partage_session
    return partage_session


def dit(n, f=lambda: 1):
    def g():
        p = os.path.join(D, n)
        with open(p + ".part", "w", encoding="utf-8") as q:
            q.write(repr(f()))
        os.replace(p + ".part", p)
    return g


def lu(n):
    with open(os.path.join(D, n), encoding="utf-8") as f:
        return eval(f.read())


def att(n):
    return quand(lambda: os.path.exists(os.path.join(D, n)), 1, 400)


def noms():
    return [q[1] for q in RO.personnes()]


def nomme(n):
    return lambda: setattr(prefs, "partage_nom", n)


def image():
    """Trois ronds différents, lisibles et transparents autour"""
    P = [RO.pixels("3F6BF5", "A"), RO.pixels("F2C230", "É"), RO.pixels("3F6BF5", "A", True)]
    ok("transparent dans les coins", all(p[y, x, 3] == 0 for p in P[:2] for x in (0, -1) for y in (0, -1)))
    ok("la lettre est claire sur un bleu, sombre sur un jaune", P[0][..., :3].min(2).max() > .95 and P[1][16:48, 16:48, :3].max(2).min() < .2)
    ok("la pastille change l'image", abs(P[0] - P[2]).max() > .5)
    ok("la lettre est au milieu", abs(float((lambda a: (a.sum(0) * range(64)).sum() / a.sum())(RO._lettre("O"))) - 31.5) < 2)
    ok("initiales", [RO.initiale(t) for t in ("ana", "  Élo", "« Ben »", "", "😀", "王")] == ["A", "É", "B", "", "", "王"])


def cliquer():
    """Le rond est le dernier bouton de la barre : sa place, au bord droit de la fenêtre"""
    u = bpy.context.preferences.system.ui_scale
    return presse(W().width - 20 * u, W().height - 13 * u)


def cache():
    docking.montre("AK_PT_remarques")


def devant():
    return docking.en_vue("AK_PT_partage")


def s():
    return PS().ouverte()


def accepte():
    bpy.ops.nemo_kit.partage(do="ACCEPTE", qui=next(iter(s().attendent)))


def plein():
    """Cinq autres personnes : trois ronds de plus, puis le nombre de celles qui restent"""
    for n, nom in enumerate(("Chloé", "Driss", "Elio", "Fatou"), 20):
        s().gens[n] = {"nom": nom, "teinte": PS().partage_messages.TEINTES[n % 8], "role": "modifier"}
    PS().redessine()


def vide():
    for n in range(20, 24):
        del s().gens[n]
    PS().redessine()


A_ = [esc, rien, lambda: ok("option éteinte : rien du réseau n'est chargé", not any(m.endswith("partage_session") for m in sys.modules)), nomme(""), cache, rien, lambda: ok("sans nom, un seul rond, sans initiale", noms() == [""], noms()), shot("1-sans-nom"),
      image, nomme("Ana"), rien, rien, shot("2-seule"), lambda: ok("le panneau n'est pas devant", not devant()), *cliquer(), rien, rien, lambda: ok("un clic sur le rond ouvre le panneau", devant()), shot("3-ouvert"),
      lambda: setattr(prefs, "partage", True), rien, lambda: PS().partage("Ana", box=False), rien, lambda: ok("je partage : mon rond reste seul", noms() == ["Ana"], noms()), dit("code", lambda: s().codes["modifier"]),
      quand(lambda: bool(s().attendent), 2), rien, lambda: ok("quelqu'un frappe : la pastille", RO._vu[0][1] and noms() == ["Ana"], RO._vu), shot("4-frappe"), accepte, quand(lambda: len(s().gens) == 2, 3), rien, rien,
      lambda: ok("son rond est là, sans pastille", noms() == ["Ana", "Ben"] and not RO._vu[0][1], RO._vu), lambda: ok("à une autre couleur", len({q[2] for q in RO.personnes()}) == 2), shot("5-deux"), dit("vu"), att("chez_ben"),
      plein, rien, rien, lambda: ok("au plus quatre ronds", len(noms()) == 6), shot("6-six"), vide, dit("pars"), quand(lambda: len(s().gens) == 1, 2), lambda: ok("il part, son rond aussi", noms() == ["Ana"], noms()),
      lambda: setattr(prefs, "partage", False), rien, lambda: ok("l'option s'éteint : le rond reste, sans partage", RO._session[0] is None and noms() == ["Ana"], noms()), shot("7-eteint"), nomme("")]
B_ = [esc, rien, lambda: setattr(prefs, "partage", True), att("code"), lambda: PS().entre("Ben", lu("code")), att("vu"), quand(lambda: s() is not None and len(s().gens) == 2, 3), rien,
      lambda: ok("chacun est le premier chez soi", noms() == ["Ben", "Ana"], noms()), shot("8-chez-ben"), dit("chez_ben"), att("pars"), lambda: PS().arrete(), rien, rien]
if ANA:
    os.makedirs(D, exist_ok=True)
    for f in os.listdir(D):
        os.remove(os.path.join(D, f))
    subprocess.Popen([*sys.argv, "--", "INVITE"])
deroule(A_ if ANA else B_)
