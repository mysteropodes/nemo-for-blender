"""Le film entier, comme à l'export : blender -b banc.blend --python essai_film.py -- <bibliothèque> <dossier> [scène,scène]
Blender avance ses clés, le moteur dessine, ffmpeg écrit un ProRes 422 pendant que l'image suivante se prépare.
Une ligne « BANC {json} » par compo, « secondes » se compare à celles de rendu_kit.py. La première compo est faite une fois à blanc."""
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lit_compo
import lit_instants
import moteur
import refus
import tranches_3d

EN_ROUTE = 2                                            # images que la carte finit pendant que Blender prépare la suivante
ATTENTE = 3                                             # images dessinées d'avance, au plus


def ecrit(tuyau, pleines, vides, rate):
    """Dans son fil : les images terminées partent vers le film, dans l'ordre"""
    while (q := pleines.get()) is not None:
        try:
            if not rate:
                tuyau.write(q)
        except OSError as e:                            # ffmpeg est tombé : on continue de vider la file, l'erreur sort à la fin
            rate.append(str(e))
        vides.put(q)


def film(scene, bibliotheque, vers):
    """→ (secondes, images)"""
    debut, images = time.perf_counter(), range(scene.frame_start, scene.frame_end + 1)
    compo = lit_compo.ouvre(scene)
    r = scene.render
    ordre = [shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{compo.largeur}x{compo.hauteur}", "-r", f"{r.fps / r.fps_base:g}", "-i", "-",
             "-vf", "scale=out_color_matrix=bt709", "-c:v", "prores_ks", "-profile:v", "2", "-pix_fmt", "yuv422p10le", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", vers]
    with moteur.Moteur(bibliotheque, compo.largeur, compo.hauteur) as m:
        m.fond(*compo.fond)
        compo.envoie(m)
        decor = tranches_3d.Tranches(compo, 16) if compo.decor else None
        p = subprocess.Popen(ordre, stdin=subprocess.PIPE)
        pleines, vides, rate = queue.Queue(), queue.Queue(), []
        for _i in range(ATTENTE):
            vides.put(m.sortie.copy())
        fil = threading.Thread(target=ecrit, args=(p.stdin, pleines, vides, rate))
        fil.start()

        def avance(reste):
            while m.en_route > reste:
                pleines.put(m.arrive(vides.get()))      # dans une image libre, que le film a fini de lire
        try:
            for f in images:
                if decor:
                    scene.frame_set(f)
                    calques = compo.image()
                    compo.envoie(m)
                    m.image(decor.image(m, calques, compo.hauteurs), False)
                else:
                    lit_instants.dessine(compo, m, f, False)
                m.part()                                # la carte finit celle-ci pendant que Blender prépare la suivante
                avance(EN_ROUTE)
            avance(0)
        finally:
            pleines.put(None)
            fil.join()
            p.stdin.close()
            code = p.wait()
            if decor:
                decor.ferme()
            compo.ferme()
    if code or rate:
        raise moteur.Erreur(f"le film n'est pas écrit : ffmpeg {code} {' '.join(rate)}")
    return time.perf_counter() - debut, len(images)


if __name__ == "__main__":
    bibliotheque, dossier, *reste = sys.argv[sys.argv.index("--") + 1:]
    voulues = reste[0].split(",") if reste else [""]
    os.makedirs(dossier, exist_ok=True)
    noms, bon = sorted(s.name for s in bpy.data.scenes if s.get("ak_compo") and any(s.name.startswith(v) for v in voulues)), True
    for i, nom in enumerate(noms[:1] + noms):
        vers = os.path.join(dossier, f"{nom if i else 'blanc'}.mov")
        try:
            t, n = film(bpy.data.scenes[nom], bibliotheque, vers)
            dit = {"secondes": round(t, 3), "images": n, "poids": os.path.getsize(vers)}
        except (refus.Refus, moteur.Erreur) as e:
            dit, bon = {"refus" if isinstance(e, refus.Refus) else "erreur": str(e)}, False
        if i:
            print("BANC " + json.dumps({"logiciel": "moteur 2d", "quoi": "rendu", "format": "PRORES", "scene": nom, **dit}, ensure_ascii=False), flush=True)
    sys.exit(not bon)
