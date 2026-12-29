"""Le film d'une compo par le moteur : Blender avance ses clés, le moteur dessine, ffmpeg écrit un ProRes 422 pendant que l'image suivante se prépare."""
import queue
import shutil
import subprocess
import threading
import time
import du_kit  # noqa: F401 — avant les modules du moteur
import lit_compo
import lit_instants
import moteur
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
    """→ (secondes, images). Lève Refus ou Erreur, compo et moteur refermés, si l'essai ne va pas au bout"""
    debut, images = time.perf_counter(), range(scene.frame_start, scene.frame_end + 1)
    r = scene.render
    with lit_compo.ouvre(scene) as compo, moteur.Moteur(bibliotheque, compo.largeur, compo.hauteur) as m:
        ordre = [shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{compo.largeur}x{compo.hauteur}", "-r", f"{r.fps / r.fps_base:g}", "-i", "-",
                 "-vf", "scale=out_color_matrix=bt709", "-c:v", "prores_ks", "-profile:v", "2", "-pix_fmt", "yuv422p10le", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", vers]
        m.fond(*compo.fond)
        compo.envoie(m)
        decor = tranches_3d.Tranches(compo, m, 16) if compo.decor else None
        try:
            _images(compo, m, images, ordre)
        finally:
            if decor:
                decor.ferme()
    return time.perf_counter() - debut, len(images)


def _images(compo, m, images, ordre):
    p = subprocess.Popen(ordre, stdin=subprocess.PIPE)
    pleines, vides, rate = queue.Queue(), queue.Queue(), []
    for _i in range(ATTENTE):
        vides.put(m.sortie.copy())
    fil = threading.Thread(target=ecrit, args=(p.stdin, pleines, vides, rate))
    fil.start()

    def avance(reste):
        while m.en_route > reste:
            pleines.put(m.arrive(vides.get()))          # dans une image libre, que le film a fini de lire
    try:
        for f in images:
            lit_instants.dessine(compo, m, f, False)
            m.part()                                    # la carte finit celle-ci pendant que Blender prépare la suivante
            avance(EN_ROUTE)
        avance(0)
    finally:
        pleines.put(None)
        fil.join()
        try:
            p.stdin.close()
        except OSError as e:
            rate.append(str(e))
        code = p.wait()
    if code or rate:
        raise moteur.Erreur(f"le film n'est pas écrit : ffmpeg {code} {' '.join(rate)}")
