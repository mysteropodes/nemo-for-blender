"""Le mode Edit avec du lourd : une vidéo lente à ouvrir a quand même ses vignettes, une bibliothèque de sons lente à lire se montre seule, et de loin le nom d'une zone reste lisible"""
import os, sys, time
sys.path.insert(0, os.environ["AK_TESTS"]); sys.path.insert(0, os.path.join(os.path.dirname(os.environ["AK_TESTS"]), "outils"))
import bpy
from ecran import *
import nemo
from bl_ext.user_default.nemo_kit import edit_dessin_montage as dm, edit_mode as M, edit_place as pl, edit_range as er, edit_sons as N, edit_sous, edit_vignettes as vig, film, sons_biblio as B
from bl_ext.user_default.nemo_kit.edit_plume import Plume
C = bpy.context
V = {"ouvre": 0, "sons": []}


class Lent(film.Film):
    """Une vidéo que le disque met longtemps à ouvrir"""

    def __init__(self, *a):
        V["ouvre"] += 1; time.sleep(.08); super().__init__(*a)


def video(nom, c):
    p, s = os.path.join(OUT, nom + ".mp4"), bpy.data.scenes.new("film")
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.fps, s.frame_start, s.frame_end = 160, 90, 100, 25, 1, 100
    s.sequence_editor_create(); s.sequence_editor.strips.new_effect("c", "COLOR", 1, 1, length=100).color = c
    s.render.image_settings.media_type = "VIDEO"
    s.render.ffmpeg.format, s.render.ffmpeg.codec, s.render.filepath, s.render.use_file_extension = "MPEG4", "H264", p, False
    bpy.ops.render.render(animation=True, scene=s.name); bpy.data.scenes.remove(s)
    return p


def debut():
    bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=10, color=(0, 0, 0), mode="2D")
    A = [nemo.montage(n, [video(n, c)]) for n, c in (("Un", (.8, .2, .1)), ("Deux", (.1, .3, .8)))]
    nemo.film("La zone du film", A); film.Film = Lent
    bpy.ops.nemo_kit.edit()


def bandes(): return [b for b in vig._bandes.values()]
def promene():
    """Le regard glisse sans arrêt : rien ne se lit pendant ce temps"""
    M.vue.x += 3; M.redessine(); V["promene"] = V.get("promene", []) + [V["ouvre"]]
def c_(): ok("rien ne se lit pendant qu'on se promène", V["promene"][2:] and len(set(V["promene"][2:])) == 1, V["promene"])
def pretes(): return len(bandes()) == 2 and not any(b.reste for b in bandes())
def c0(): ok("les deux vidéos lentes ont toutes leurs vignettes", pretes() and all(len(b.lus) == b.n for b in bandes()), [(b.img, len(b.lus), b.n) for b in bandes()]); ok("sans être rouvertes sans fin", V["ouvre"] <= sum(b.n for b in bandes()), V["ouvre"])


def de_loin():
    p = er.mesure(); x, y, w, h = p.tout(); M.vue.x, M.vue.y, M.vue.k = x - 200, y - 200, .2; M.redessine()
def c1():
    p = er.mesure(); q = Plume(M.vue.W, M.vue.H, M.u()); z = p.d["zones"][0]
    a = dm.boite_onglet(q, z["n"], M.vue.zone(p, z)); L = [dm.boite_onglet(q, M.scene_de(e["id"]).name, M.vue.ecran(p.rect(e))) for e in p.d["edits"]]
    ok("de loin, le nom de la zone ne touche pas ceux des montages", all(a[1] + a[3] <= b[1] or a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] for b in L), (a, L))
    ok("un clic sur ce nom vise la zone", edit_sous.sous(p, a[0] + a[2] / 2, a[1] + a[3] / 2) == ("zone", z["id"]), edit_sous.sous(p, a[0] + a[2] / 2, a[1] + a[3] / 2))
    M.vue.k = 1.2; ok("de près, il reste sur le bord de la zone", all(abs(u - v) < .01 for u, v in zip(M.vue.zone(p, z), M.vue.ecran(p.rect(z)))), (M.vue.zone(p, z), M.vue.ecran(p.rect(z))))


def sons_lents():
    vrai, haut = B._lit, N._haut
    B._lit = lambda S: (time.sleep(1.5), vrai(S))[1]
    N._haut = lambda q, L: (V["sons"].append(len(N.liste())), haut(q, L))
    B._vu.update(L=[], n=0); N.P["cle"] = None; B.relire(); N.P["ouvert"] = True; M.redessine()
def c2(): ok("les sons se montrent dès qu'ils sont lus, sans bouger la souris", V["sons"][:1] == [0] and V["sons"][-1] == len(N.liste()) >= 50, V["sons"])


lance([debut, rien, rien, quand(lambda: M.E["vu"], 2), *[promene] * 20, c_, quand(pretes, 2, 60), c0, quand(lambda: M.vue.vise is None, 2), de_loin, rien, rien, shot("de_loin"), c1, sons_lents, *[rien] * 9, c2])
