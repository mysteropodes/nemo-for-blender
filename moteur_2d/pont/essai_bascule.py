"""La bascule vers Blender : blender -b kit_11.blend --python essai_bascule.py -- <bibliothèque> <dossier>. En petit : 480 de large, quatre images."""
import os
import sys
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bascule
import du_kit  # noqa: F401 — avant les modules du moteur
import lit_instants
import refus

bon = []
bibliotheque, dossier = sys.argv[-2:]
os.makedirs(dossier, exist_ok=True)


def ok(nom, vrai, dit=""):
    bon.append(bool(vrai))
    print(f"BANC {'ok' if vrai else 'ECHEC'} {nom} {dit}", flush=True)


def compte():
    return [len(getattr(bpy.data, n)) for n in ("scenes", "objects", "cameras", "worlds", "collections")] + [len(bpy.app.handlers.frame_change_post)]


def essaie(nom, avec=None):
    vers = os.path.join(dossier, nom + ".mov")
    dit = bascule.rends(s, avec or bibliotheque, vers)
    return dit, os.path.exists(vers) and os.path.getsize(vers) > 1000 and dit["images"] == 4


s = next(q for q in bpy.data.scenes if q.name.startswith("1_"))
s.render.resolution_x, s.render.resolution_y = 480, 270
s.frame_end, s.eevee.taa_render_samples = s.frame_start + 3, 4
dit, la = essaie("moteur")
ok("une compo que le moteur connaît : c'est lui", la and dit["par"] == "moteur 2d", dit)
avant = compte()

s.render.use_freestyle = True
dit, la = essaie("refus")
ok("une compo refusée : Blender, avec la raison", la and dit["par"] == "Blender" and dit["raison"] and not dit["surprise"], dit)
s.render.use_freestyle = False

vraie, vues = lit_instants.dessine, []


def au_milieu(compo, m, image, *reste):
    vues.append(image)
    if len(vues) == 3:
        refus.non("un refus à la troisième image")
    return vraie(compo, m, image, *reste)


lit_instants.dessine = au_milieu
dit, la = essaie("milieu")
ok("un refus au milieu : Blender refait tout le film", la and len(vues) == 3 and dit["par"] == "Blender" and not dit["surprise"], dit)


def casse(*_a):
    raise KeyError("inattendu")


lit_instants.dessine = casse
dit, la = essaie("surprise")
ok("un défaut du moteur : le film se fait, et le défaut se dit", la and dit["par"] == "Blender" and dit["surprise"], dit)
lit_instants.dessine = vraie

dit, la = essaie("sans", os.path.join(dossier, "absente.so"))
ok("sans la bibliothèque : Blender", la and dit["par"] == "Blender" and not dit["surprise"], dit)
ok("rien ne reste dans le projet", compte() == avant, (avant, compte()))
dit, la = essaie("encore")
ok("le moteur reprend dès qu'il peut", la and dit["par"] == "moteur 2d", dit)
print("RESULTAT", "ok" if all(bon) else "ECHEC")
sys.exit(not all(bon))
