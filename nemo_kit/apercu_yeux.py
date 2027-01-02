"""L'aperçu en mémoire : ce qui décide quels calques se voient, hors des fiches. Si ni lui ni les fiches n'ont changé, la carte des clés reste vraie, et l'on s'épargne de la refaire : sur un long montage, c'est le plus long"""
from . import apercu_fiche, dossier, film_marques, temps_lecture, tl_vue
from .units import T


def releve(scene, vl):
    """Tout ce que lit apercu_cles.visibles sans passer par une fiche. Les clés du temps des dossiers, elles, sont dans la fiche de leur contrôle"""
    say, boites = tl_vue.judge(scene), (scene.collection, *scene.collection.children_recursive)
    calques = [(o.session_uid, o.name, apercu_fiche.cache(o), o.hide_get(view_layer=vl), say(o), dossier.is_ctl(o), dossier.LOW in o) for o in scene.objects]
    dedans = dossier.inside(scene)
    return dedans and dedans.session_uid, temps_lecture.used(scene), calques, [_boite(c, scene) for c in boites], [k.session_uid for k in film_marques.films(scene)]


def _anime(k):
    """Un temps animé change à chaque image : sa courbe, elle, est dans la fiche"""
    ad = k.animation_data
    return ad is not None and any(c.data_path == temps_lecture.PATH for c in (*ad.drivers, *T().curves_of(k)))


def _boite(c, scene):
    k = dossier.ctl(c)
    temps = k and (k.session_uid, k.ak_duree, k.ak_entree, k.ak_sortie, temps_lecture.on_(k) and (not _anime(k) and k[temps_lecture.KEY], k.get(temps_lecture.ZERO), temps_lecture.rate(scene, k), "ak_cp" in k))
    return c.session_uid, [o.session_uid for o in c.objects], [q.session_uid for q in c.children], temps
