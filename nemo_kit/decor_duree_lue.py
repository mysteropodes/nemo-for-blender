"""Le début et la fin d'un objet de la scène 3D, tels qu'ils sont écrits sur lui. Ses liens sont faits dans decor_duree.py"""
DEBUT, FIN = "ak_debut3d", "ak_fin3d"
OEIL = "ak_oeil3d"                                      # l'œil fermé d'un objet dont la visibilité a déjà ses liens : 1, il reste caché
VUES = ("hide_render", "hide_viewport")
NOM = "ak_d"                                            # début du nom des variables de ces liens


def duree(o):
    """(première image, dernière) si l'objet en a une à lui, ou None"""
    return (int(o[DEBUT]), int(o[FIN])) if DEBUT in o and FIN in o else None


def liens(o):
    return [d for d in o.animation_data.drivers if d.data_path in VUES and len(d.driver.variables) and d.driver.variables[0].name.startswith(NOM)] if o.animation_data else []


def cache(o, oui=None):
    """L'œil d'un objet qui a ces liens : le lire, ou le changer"""
    if oui is not None:
        o[OEIL] = int(oui)
        o.update_tag(refresh={"OBJECT"})
    return bool(o.get(OEIL))
