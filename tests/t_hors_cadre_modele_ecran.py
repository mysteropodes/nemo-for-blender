"""Un modèle 3D à cheval sur le bord de la compo : ce qui dépasse, la lecture gardée et la vue suspendue vont avec le moteur de l'aperçu, quel qu'il soit (2D, 3D, ou Blender)"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import lu, photo, dessine, AG, AL, AI
import modeles_essai as E
from types import SimpleNamespace as N
from bl_ext.user_default.nemo_kit import apercu_moteur as AM, comp, hors_cadre_garde as HG, modele3d, verr_maj, vue_figee as VF, vue_figee_etat as VE
touche_ = [False]; verr_maj.enfoncee = lambda: touche_[0]; C = {}
VUE = lambda: A("VIEW_3D")
def monte():
    AG.reglages().apercu = True; E.objets(OUT); compo(w=960, h=540, n=10, mode="3D"); ajoute("SOLID", "Fond", color=(.1, .12, .3)); S().eevee.taa_samples = 4
    b, _ = modele3d.ajoute(bpy.context, OUT + "/objets.glb"); u = O("Fond").dimensions.x; C.update(b=b.name, u=u); b.scale *= .7; bouge(b, "location", (0, (.5 * u, 0, .1 * u)), (9, (.5 * u, .12 * u, .1 * u))); S().frame_set(0); bpy.ops.object.select_all(action="DESELECT")
def espionne():
    f = AM.prend; C["par"] = []; AM.prend = lambda *a: (lambda t: (C["par"].append(t is not None), t)[1])(f(*a))
def V(do, v=""):
    def f():
        with vue(): bpy.ops.nemo_kit.viewer(do=do, value=v)
    return f
def voit(q): return lambda: (VUE().tag_redraw(), dessine(16), photo(q))
def coupe(q):
    """(la compo, la bande à droite de son cadre)"""
    r = G("VIEW_3D", "WINDOW"); i = lu(q) * 255; k = i.shape[1] / W().width; x0, y0, x1, y1 = comp.frame(N(scene=S()), r, VUE().spaces.active.region_3d); y = slice(int((r.y + y0 + 3) * k), int((r.y + y1 - 3) * k))
    return i[y, int((r.x + x0 + 3) * k):int((r.x + x1 - 3) * k)], i[y, int((r.x + x1 + 4) * k):int((r.x + x1 + (x1 - x0) * .3) * k)]
plein = lambda m: float((np.abs(m - m[0, -1]).max(2) > 24).mean() * 100)
ecart = lambda a, b: float((np.abs(a - b).max(2) > 40).mean() * 100)
def juge(): (a, x), (b, y) = coupe("ferme"), coupe("ouvert"); ok("dans le cadre, rien ne change", ecart(a, b) < .5, ecart(a, b)); ok("le modèle se voit hors du cadre", plein(x) < 1 < plein(y), (plein(x), plein(y)))
def garde(): S().use_preview_range, S().frame_preview_start, S().frame_preview_end = True, 0, 9; print("INFO moteur", AM.nom(S()) or "Blender", flush=True)
def juge_lecture(): f = AL.image(); photo("lecture"); a, x = coupe("lecture"); AL.arrete(); ok("l'aperçu lit", f is not None, f); ok("en lecture, le modèle déborde aussi", plein(x) > 1, plein(x)); print("INFO images par le moteur", sum(C["par"]), "sur", len(C["par"]), flush=True)
def vient(): S().frame_set(5)
def juge_figee(): (a, x), (b, y) = coupe("vive"), coupe("figee"); ok("la vue est suspendue", VE.figee(VUE())); ok("l'image suspendue est celle qu'on voyait", ecart(a, b) < 1.5 and ecart(x, y) < 1.5, (ecart(a, b), ecart(x, y)))
def juge_reste(): a, b = coupe("figee"), coupe("reste"); ok("à une autre image, rien ne bouge", ecart(a[0], b[0]) == 0 == ecart(a[1], b[1]))
def fini(): ok("relâchée, la vue vit", not VE.figee(VUE())); AG.vide()
R4 = [rien] * 4
lance([monte, espionne, *R4, V("zoom", "50"), *R4, voit("ferme"), V("wide"), *R4, voit("ouvert"), juge, garde, quand(lambda: len(HG.RESERVE) >= 10, 1, 90), lambda: AL.joue(bpy.context), *R4, juge_lecture, *R4,
       vient, *R4, voit("vive"), lambda: touche_.__setitem__(0, True), *R4, voit("figee"), juge_figee, lambda: S().frame_set(0), *R4, voit("reste"), juge_reste, lambda: touche_.__setitem__(0, False), *R4, fini], .25)
