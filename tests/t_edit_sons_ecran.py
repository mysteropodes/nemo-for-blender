"""La bibliothèque de sons dans le bac à sable : ouvrir, chercher, écouter, mettre en favori, glisser sur un montage, ajouter ses propres dossiers"""
import os, sys, wave
sys.path.insert(0, os.environ["AK_TESTS"])
import bpy
from ecran import *
from bl_ext.user_default.nemo_kit import apercu_son, edit_clips as ec, edit_fondu as ef, edit_mode as M, edit_range as er, edit_sons as N, sons_biblio as B, sons_ecoute as Ec
from bl_ext.user_default.nemo_kit.edit_plan import trouve
C, P = bpy.context, N.P
V = {}
SONS = os.path.join(OUT, "mes_sons_lies")


def son(p):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with wave.open(p, "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", "")); w.writeframes(b"\x00\x40\x00\xc0" * 4000)


def debut():
    apercu_son.FORT[0] = 0.0; B.etat().update(dossiers=[], etoiles=[], recents=[], place=None, survol=False)
    son(os.path.join(SONS, "Rue", "klaxon.wav")); son(os.path.join(SONS, "porte.wav")); son(os.path.join(OUT, "vrac", "grelot.wav"))
    bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=10, color=(0, 0, 0), mode="2D")
    s = S(); s.name = "Un"; s[ec.MONTAGE] = 1
    i = bpy.data.images.new("rouge", 640, 360); i.generated_color = .8, .1, .1, 1; i.filepath_raw, i.file_format = os.path.join(OUT, "rouge.png"), "PNG"; i.save()
    with ef.geste(C, s):
        ec.pose(C, bpy.data.images.load(i.filepath_raw), s.frame_start, 1)
    ec.nouveau(s, "Deux"); W().scene = s
    bpy.ops.nemo_kit.edit()


def px(x, y): r = G("NODE_EDITOR", "WINDOW"); u = M.u(); return r.x + x * u, r.y + r.height - y * u
def milieu(r): return px(r[0] + r[2] / 2, r[1] + r[3] / 2)
def rang(n, d=60): r = N.Place().ligne(n); return px(r[0] + d, r[1] + r[3] / 2)
def case(nom): L = N.colonne(); return milieu(N.Place().case(next(n for n, q in enumerate(L) if q[2] == nom)))
def noms(): return [q["nom"] for q in N.liste()]
def tape(t): return [q for c in t for q in (lambda c=c: ev(*milieu(N.Place().champ), c.upper() if c != " " else "SPACE", "PRESS", unicode=c), rien)]


def maj_s(): touche("S", "NODE_EDITOR", shift=True)
def c0(): ok("Maj S ouvre la bibliothèque", P["ouvert"]); ok("cinquante sons fournis, tous nommés", len(noms()) == 50 and not any("_" in n for n in noms()), len(noms()))
def zoom(): V["k"] = M.vue.k; ev(*rang(1), "WHEELDOWNMOUSE", "PRESS")
def c1(): ok("la molette fait défiler la liste, pas le plan", P["defile"] == N.LIGNE and M.vue.k == V["k"], (P["defile"], M.vue.k)); P["defile"] = 0
def vue(): photo(os.path.join(OUT, "tout.png"))
def cherche(): clic(*milieu(N.Place().champ))
def c2(): ok("la recherche trouve par le nom ou le sens", 0 < len(noms()) < 12 and P["champ"].text == "impact", (P["champ"].text, noms())); V["q"] = N.liste()[0]
def c2b(): ok("les touches n'ont rien coupé ni changé d'outil", M.E["outil"] == "V", M.E["outil"])
def ecoute():
    joue = Ec.joue; V["oui"] = []                       # un son court peut être fini avant le contrôle
    Ec.joue = lambda *a: V["oui"].append((a[0], joue(*a))) or V["oui"][-1][1]
    clic(*rang(0))
def c3(): ok("un clic l'écoute, sans l'ajouter au projet", P["choisi"] == V["q"]["chemin"] and V["oui"] == [(V["q"]["chemin"], True)] and not bpy.data.sounds, (P["choisi"], V["oui"], list(bpy.data.sounds)))
def etoile(): r = N.Place().ligne(0); clic(*px(r[0] + r[2] - 13, r[1] + r[3] / 2))
def favoris(): clic(*case("Favoris"))
def vide(): clic(*milieu(N.Place().vide))
def c4(): ok("l'étoile le range dans les favoris", noms() == [V["q"]["nom"]], noms())
def photo_(): photo(os.path.join(OUT, "sons.png"))
def but():
    x, y, w, h = M.vue.ecran(er.mesure().rect(trouve(er.mesure().d, er.lis()["edits"][0]["id"]))); return px(x + w * .5, y + h * .8)
def ailleurs(): N.place((20, 60, 480, 330)) if but()[0] > G("NODE_EDITOR", "WINDOW").width / 2 else N.place((M.vue.W - 490, 10, 480, 330)); M.redessine()
def prend(): V["a"] = rang(0); ev(*V["a"]); ev(*V["a"], "LEFTMOUSE", "PRESS")
def vers(t): return lambda: ev(*(V["a"][i] + (but()[i] - V["a"][i]) * t for i in (0, 1)))
def echap(): ev(*but(), "ESC", "PRESS")
def leve(): ev(*but(), "LEFTMOUSE", "RELEASE")
def clips(): return [c for e in er.lis()["edits"] for c in M.montage(e["id"]).clips if c.genre == "SOUND"]
def c5(): ok("Échap repose le son : rien ne reste dans le projet", not bpy.data.sounds and not clips(), (list(bpy.data.sounds), clips()))
def c6():
    x = bpy.data.sounds[0] if bpy.data.sounds else None
    ok("lâché sur un montage, il y est", [c.nom for c in clips()] == [V["q"]["nom"]], [c.nom for c in clips()]); ok("il est rangé dans le projet, sous son nom", x and x.packed_file is not None and x.name == V["q"]["nom"], x and x.name)
    ok("il passe dans les récents", B.etat()["recents"] == [B.numero(V["q"])], B.etat()["recents"])
def lie(): ok("un dossier à soi s'ajoute", bpy.ops.nemo_kit.sons_lie("EXEC_DEFAULT", directory=SONS) == {"FINISHED"}); B.relire(True)
def c7(): ok("ses sons et ses sous-dossiers sont là", noms() == ["porte", "klaxon"] and any(q[2] == "Rue" for q in N.colonne()), (noms(), N.colonne()))
def rue(): clic(*case("Rue"))
def c8(): ok("un sous-dossier se choisit", noms() == ["klaxon"], noms())
def lache_fichier():
    M.E["clic"] = tuple(v + 40 for v in N.cadre()[:2]); a = A("NODE_EDITOR")
    with C.temp_override(window=W(), area=a, region=G("NODE_EDITOR", "WINDOW")): bpy.ops.nemo_kit.edit_importe("EXEC_DEFAULT", filepath=os.path.join(OUT, "vrac", "grelot.wav"))
    B.relire(True)
def c9(): ok("un fichier lâché sur le panneau entre dans Mes sons", P["ou"] == ("moi", "") and "grelot" in noms() and os.path.isfile(os.path.join(B.a_moi(), "grelot.wav")), (P["ou"], noms()))
def delie(): bpy.ops.nemo_kit.sons_fait(do="DELIE", v=os.path.normpath(SONS)); B.relire(True)
def c10(): ok("retirer un dossier ne touche pas à ses fichiers", os.path.isfile(os.path.join(SONS, "porte.wav")) and not B.etat()["dossiers"] and P["ou"] == ("", "")); os.remove(os.path.join(B.a_moi(), "grelot.wav"))
def titre(): V["r"] = N.cadre(); x, y = px(V["r"][0] + 200, V["r"][1] + 12); V["t"] = x, y; ev(x, y); ev(x, y, "LEFTMOUSE", "PRESS")
def bouge(): ev(V["t"][0] + 30, V["t"][1] - 24)
def pose(): ev(V["t"][0] + 30, V["t"][1] - 24, "LEFTMOUSE", "RELEASE")
def c11(): ok("le panneau se déplace, et sa place est gardée", N.cadre()[:2] != V["r"][:2] and B.etat()["place"] == [round(v) for v in N.cadre()], (V["r"], N.cadre(), B.etat()["place"]))
def ferme(): clic(*milieu(N.Place().ferme))
def c12(): ok("la croix le ferme et fait taire le son", not P["ouvert"] and Ec.ici()[0] is None)


calme = quand(lambda: M.vue.vise is None, 2)
glisse = [prend, rien, vers(.1), rien, vers(.5), rien, vers(1), rien, vers(1), rien]
lance([debut, rien, rien, quand(lambda: M.E["vu"], 2), calme, maj_s, rien, quand(lambda: not B.lit() and B.version(), 2), rien, c0, zoom, rien, c1, quand(lambda: not Ec._todo, 2), vue, cherche, rien, *tape("impact"), rien, c2, c2b, ecoute, rien, c3, etoile, rien, vide, rien, favoris, rien, c4,
       ailleurs, rien, quand(lambda: not Ec._todo, 2), photo_, *glisse, echap, rien, c5, *glisse, leve, rien, calme, c6, lie, rien, c7, rue, rien, c8, lache_fichier, rien, c9, delie, rien, c10, titre, rien, bouge, rien, pose, rien, c11, ferme, rien, c12])
