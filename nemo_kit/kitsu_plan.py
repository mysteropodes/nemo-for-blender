"""Un plan de Kitsu dans une compo : la créer à sa taille et se souvenir de quel plan il s'agit.
Le projet ne garde que les numéros du plan et de la tâche, et leurs noms : ni adresse du serveur, ni compte, ni clé."""
import bpy
from . import comp, kitsu_lu

LIEN = "ak_kitsu"                                       # sur la scène : {"projet", "plan", "tache", "nom", "cadence"}


def lien(s):
    """{…} si cette compo est un plan de Kitsu, sinon None"""
    d = s.get(LIEN)
    return d.to_dict() if d is not None and hasattr(d, "to_dict") else None


def relie(s, tache, plan, nom, projet):
    s[LIEN] = {"projet": plan.get("project_id") or projet.get("id") or "", "plan": plan["id"], "tache": tache["id"], "nom": nom, "cadence": kitsu_lu.cadence(plan, projet)}


def delie(s):
    if LIEN in s:
        del s[LIEN]


def cree(plan, projet):
    """Une compo neuve à la taille, à la cadence et à la durée du plan"""
    s = bpy.data.scenes.new(plan.get("name") or "Plan")
    cad, n, (w, h) = kitsu_lu.cadence(plan, projet), kitsu_lu.duree(plan, projet), kitsu_lu.taille(plan, projet)
    comp.setup(s, w, h, cad, n / cad, comp.GREY, "2D")
    s.frame_end = s.frame_start + n - 1                 # compté, pas recalculé depuis des secondes
    if hasattr(s, "ak_timeline"):
        s.ak_timeline = True
    return s


def ecart(s, plan, projet):
    """Ce qui ne va pas entre la compo et le plan, en quelques mots. Vide si tout colle"""
    r, out = s.render, []
    w, h = kitsu_lu.taille(plan, projet)
    if (r.resolution_x, r.resolution_y) != (w, h):
        out.append(f"{w} × {h} dans Kitsu")
    if abs(r.fps / r.fps_base - kitsu_lu.cadence(plan, projet)) > .01:
        out.append(f"{kitsu_lu.cadence(plan, projet):g} i/s dans Kitsu")
    n = kitsu_lu.duree(plan, projet)
    if s.frame_end - s.frame_start + 1 != n:
        out.append(f"{n} images dans Kitsu")
    return out


def deja(tache):
    """La compo déjà reliée à cette tâche, s'il y en a une dans le projet"""
    return next((s for s in bpy.data.scenes if (lien(s) or {}).get("tache") == tache), None)
