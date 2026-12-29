"""La bascule : le moteur fait le film s'il sait dessiner la compo, sinon Blender le fait, comme aujourd'hui. Rien à choisir.
blender -b projet.blend --python bascule.py -- <bibliothèque> <dossier> [scène,scène]

Un film est fait d'un bout à l'autre par le même : si une image du milieu est refusée, Blender reprend tout, pour que rien ne saute à l'écran."""
import json
import os
import sys
import time
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import du_kit  # noqa: F401 — avant les modules du moteur
import moteur
import refus
from film import film


def par_blender(scene, vers):
    """Le même film par l'export du kit → (secondes, images)"""
    bpy.context.window_manager.windows[0].scene = scene
    debut = time.perf_counter()
    fait = bpy.ops.nemo_kit.export(filepath=vers, kind="PRORES", profile="422_STD", size="100", span="COMP")
    if fait != {"FINISHED"} or not os.path.exists(vers):
        raise RuntimeError(f"« {scene.name} » : l'export du kit n'a rien écrit")
    return time.perf_counter() - debut, scene.frame_end - scene.frame_start + 1


def rends(scene, bibliotheque, vers):
    """→ {"par", "secondes", "images"}, et si c'est Blender : "raison", "surprise" (vrai quand ce n'est ni un refus ni une panne du moteur : à corriger ici)"""
    if os.path.exists(vers):
        os.remove(vers)
    image, raison = scene.frame_current, None
    try:
        t, n = film(scene, bibliotheque, vers)
        return {"par": "moteur 2d", "secondes": round(t, 3), "images": n}
    except (refus.Refus, moteur.Erreur, OSError) as e:  # OSError : la bibliothèque manque, ou n'est pas faite pour cette machine
        raison, surprise = str(e), False
    except Exception as e:                              # une image du kit vaut mieux qu'un export qui s'arrête
        raison, surprise = f"{type(e).__name__} : {e}", True
    if os.path.exists(vers):                            # le début du film abandonné
        os.remove(vers)
    scene.frame_set(image)
    t, n = par_blender(scene, vers)
    return {"par": "Blender", "secondes": round(t, 3), "images": n, "raison": raison, "surprise": surprise}


if __name__ == "__main__":
    bibliotheque, dossier, *reste = sys.argv[sys.argv.index("--") + 1:]
    voulues, bon = reste[0].split(",") if reste else [""], True
    os.makedirs(dossier, exist_ok=True)
    for nom in sorted(s.name for s in bpy.data.scenes if s.get("ak_compo") and any(s.name.startswith(v) for v in voulues)):
        dit = rends(bpy.data.scenes[nom], bibliotheque, os.path.join(dossier, f"{nom}.mov"))
        bon = bon and not dit.get("surprise")
        print("BANC " + json.dumps({"scene": nom, **dit}, ensure_ascii=False), flush=True)
    sys.exit(not bon)
