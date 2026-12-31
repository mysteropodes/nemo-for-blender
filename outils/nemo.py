"""Nemo Kit depuis un terminal, sans ouvrir de fenêtre. Se lance avec le Blender où le kit est installé :

  blender -b [projet.blend] --python-exit-code 1 --python outils/nemo.py -- etat
  blender -b --python-exit-code 1 --python outils/nemo.py -- catalogue [effets|commandes] [mot]
  blender -b [projet.blend] --python-exit-code 1 --python outils/nemo.py -- script film.jsx --vers projet.blend
  blender -b projet.blend --python-exit-code 1 --python outils/nemo.py -- image essai.png --image 25 --compo Annonce
  blender -b projet.blend --python-exit-code 1 --python outils/nemo.py -- rendre film.mp4 --format MP4 --compo Annonce

La réponse tient sur une ligne qui commence par « NEMO », suivie de JSON : Blender écrit aussi sur la sortie. Le projet ouvert n'est jamais réécrit, sauf si --vers porte son nom."""
import argparse
import json
import os
import sys
import bpy

KIT = "bl_ext.user_default.nemo_kit"


def kit(nom):
    """Un module du kit, où que Blender ait rangé l'extension"""
    import importlib
    base = next((k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "nemo_kit"), KIT)
    return importlib.import_module(f"{base}.{nom}")


def dit(d):
    print("NEMO " + json.dumps(d, ensure_ascii=False), flush=True)


def compos():
    r = kit("reperes")
    return [s for s in bpy.data.scenes if r.in_comp(s) and not r.backstage(s)]


def choisie(nom):
    """La compo demandée ; sans nom, celle qui est ouverte, ou la première du projet"""
    L = compos()
    s = next((s for s in L if s.name == nom), None) if nom else bpy.context.scene if bpy.context.scene in L else next(iter(L), None)
    if s is None:
        raise SystemExit(f"Pas de compo « {nom} ». Il y a : {', '.join(s.name for s in L) or 'aucune'}")
    bpy.context.window_manager.windows[0].scene = s
    return s


# ---------------------------------------------------------------- lire
def calque(o, s):
    f, pile, t = kit("fx_table"), kit("fx_pile"), kit("reperes").T()
    a, b = t.span_of(o, s)
    d = {"nom": o.name, "type": o.type, "images": [a, b], "position": [round(o.ak_x, 2), round(o.ak_y, 2)], "echelle": [round(o.ak_sx, 2), round(o.ak_sy, 2)],
         "rotation": round(o.ak_r, 2), "opacite": round(o.get("ak_opacite", 100.0), 2), "parent": o.parent.name if o.parent else None}
    if o.type == "FONT":
        d["texte"] = o.data.body
    d["effets"] = [{"numero": i, "sorte": k, "nom": f.FX[k][0], "actif": bool(on)} for i, k, on in pile.stack(o) if k in f.FX]
    c, source = (kit("dossier").folder(o, s), kit("comp_lu").comp_of(o)) if kit("dossier").is_ctl(o) else (None, None)
    porte = c or o.active_material
    d["mode"] = getattr(porte, "ak_mode", "NORMAL") if porte else "NORMAL"
    d["garde_la_transparence_du_dessous"] = bool(porte and "ak_garde" in porte)
    d["masques"] = [q.nom for _i, q in kit("caches").drawn(o)]
    if source:
        d["compo_posee"] = source.name
    d["cles"] = {}
    for c in t.curves_of(o):
        d["cles"].setdefault(c.data_path, set()).update(round(q.co.x, 2) for q in c.keyframe_points)
    d["cles"] = {p: sorted(v) for p, v in d["cles"].items()}
    return d


def etat(_a):
    """Les compos du projet et leurs calques, du dessus au dessous"""
    ordre = kit("script_reperes").order
    r, w, avant = [], bpy.context.window_manager.windows[0], bpy.context.scene
    for s in compos():
        w.scene = s                                         # les positions se lisent dans la compo ouverte
        r.append({"compo": s.name, "taille": [s.render.resolution_x, s.render.resolution_y], "ips": round(s.render.fps / s.render.fps_base, 3), "images": [s.frame_start, s.frame_end],
                  "calques": [calque(o, s) for o in ordre(s)]})
    w.scene = avant
    dit(r)


def catalogue(a):
    """Les effets et leurs réglages, ou les commandes et leurs options. Avec un mot : seulement ce qui le contient"""
    mot = a.mot.lower()
    if a.quoi == "effets":
        f = kit("fx_table")
        L = [{"sorte": k, "nom": v[0], "famille": v[1], "sur": v[2], "reglages": [{"cle": q[0], "nom": q[1], "genre": q[2], "depart": q[3] if len(q) > 3 else None, "bornes": list(q[4:6])} for q in v[3]]} for k, v in f.FX.items()]
    else:
        L = []
        for n in dir(bpy.ops.nemo_kit):
            r = getattr(bpy.ops.nemo_kit, n).get_rna_type()
            L.append({"commande": "nemo_kit." + n, "nom": r.name, "aide": r.description, "options": {p.identifier: [e.identifier for e in p.enum_items] if p.type == "ENUM" else p.type for p in r.properties if p.identifier != "rna_type"}})
    dit([d for d in L if mot in json.dumps(d, ensure_ascii=False).lower()])


# ---------------------------------------------------------------- faire
def masque(o, points):
    """Pour du code Python : découpe le calque o par ce polygone, points en pixels depuis le coin haut gauche → la forme du masque. À la souris, c'est la plume qui le fait"""
    from mathutils import Vector
    plume, points_plume, s, dit_ = kit("pen"), kit("pen_points"), bpy.context.scene, []
    x = points_plume.new_layer(bpy.context, o)
    kit("groupes_3d").attache(x, o)
    w, h, sur = s.render.resolution_x, s.render.resolution_y, o.matrix_world.inverted()
    P = [sur @ Vector(((a - w / 2) / 100, (h / 2 - b) / 100, 0)) for a, b in points]
    points_plume.write(x.data, [{"closed": True, "pts": [[p, p, p, False] for p in P]}])
    plume.cut(type("Note", (), {"report": lambda _s, _genre, mot: dit_.append(mot)})(), bpy.context, o, x)
    kit("mattes").settle(s)
    if x not in [q.obj for _i, q in kit("caches").drawn(o)]:
        raise SystemExit("Ce calque ne prend pas de masque : " + " ".join(dit_))
    return x


def montage(nom, medias):
    """Pour du code Python : un montage du mode Edit où ces médias se suivent, dans l'ordre → sa compo. Un média : un fichier, ou (fichier, début, durée), en secondes.
    Une compo se donne par son nom. Un son se pose au début, sous les images"""
    ec, er = kit("edit_clips"), kit("edit_range")
    s = ec.nouveau(bpy.context.scene, nom)
    s.name = s.name if nom in bpy.data.scenes else nom
    t = er.mesure().tout()
    i, au = er.montage(s, t[0] + t[2] + 100 if t else 50, t[1] if t else 90)["id"], 0.0
    er.ecris()
    for q in medias:
        chemin, debut, duree = (q, 0, None) if isinstance(q, str) else (*q, None)[:3]
        x = bpy.data.scenes.get(chemin)
        if x is None:
            chemin = os.path.abspath(chemin)
            if not os.path.isfile(chemin):
                raise SystemExit("Fichier introuvable : " + chemin)
            x = (bpy.data.sounds if chemin.lower().endswith(tuple(kit("footage").SND)) else bpy.data.images).load(chemin, check_existing=True)
        son, m = isinstance(x, bpy.types.Sound), ec.lis(s)
        duree = duree or er.duree(x) - debut
        vise = {"m": i, "rang": m.nv if son else m.nv - 1, "s": 0 if son else au, "d": duree}
        if kit("edit_faire").poser(x, vise, prise=(debut, debut + duree)) is None:
            raise SystemExit("Impossible à poser dans le montage : " + chemin)
        au += 0 if son else duree
    return s


def film(nom, montages, transition="fondu", duree=1.0):
    """Pour du code Python : ces montages l'un après l'autre, reliés par des flèches dans une zone → la compo du film.
    transition : coupe, fondu, volet, iris, lames, eventail, paves ou pousse ; duree en secondes"""
    er = kit("edit_range")
    p = er.mesure()
    L = [next(e for e in p.d["edits"] if er.cible(e["id"]) == s) for s in montages]
    for a, b in zip(L, L[1:]):
        p.relier(a["id"], b["id"], transition, duree)
    z = p.englober(L, er.noms())
    z["n"] = nom
    kit("edit_faire").accorde()
    s = bpy.context.window.scene = kit("edit_film").scene_de(z)
    return s


def script(a):
    """Lance un .jsx. Un script qui se trompe sort en erreur, et rien n'est enregistré"""
    if not kit("js").available():                       # charge aussi le moteur avant le fil du script
        raise SystemExit("Le moteur JavaScript du kit manque sur cette machine")
    r = kit("scripts").launch(os.path.abspath(a.fichier))
    notes = list(kit("script_reperes").notes)
    attend = r in kit("scripts").open_                  # une fenêtre ouverte, une question, une autorisation : personne ici pour répondre
    dit({"erreur": r.err or None, "attend_une_reponse": attend, "journal": r.log, "sans_equivalent": notes, "compos": [s.name for s in compos()]})
    if r.err:
        raise SystemExit("Le script s'est arrêté : " + r.err)
    if attend:
        r.close()
        raise SystemExit("Le script ouvre une fenêtre ou pose une question : le lancer dans Blender, menu Fichier › Scripts")
    if a.vers:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.vers))


def image(a):
    """Une image de la compo en PNG, pour vérifier son travail avant un vrai rendu"""
    s = choisie(a.compo)
    if a.image is not None:
        s.frame_set(a.image)
    r = s.render
    kit("export").configure(s, "MP4", "")               # avec le fond de la compo
    r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format, r.filepath, r.resolution_percentage = "PNG", os.path.abspath(a.fichier), a.taille
    kit("viewer").before_render(s)
    bpy.ops.render.render(write_still=True, scene=s.name)
    dit({"fichier": r.filepath, "compo": s.name, "image": s.frame_current})


def rendre(a):
    s, f = choisie(a.compo), os.path.abspath(a.fichier)
    if a.format != "PNG":
        f = kit("renders").free(f, a.format)                # le nom est pris : le film s'écrit à côté, et la réponse dit où
    if bpy.ops.nemo_kit.export(filepath=f, kind=a.format, image=a.images, size=a.taille, span=a.duree, finesse=a.bords, moteur=a.moteur) != {"FINISHED"}:
        raise SystemExit("Le rendu n'a pas pu se faire")
    dit({"fichier": f, "compo": s.name, "format": a.format})


def lire(args):
    p = argparse.ArgumentParser(prog="nemo.py", description="Nemo Kit depuis un terminal")
    q = p.add_subparsers(dest="ordre", required=True)
    q.add_parser("etat", help="les compos et leurs calques").set_defaults(fait=etat)
    c = q.add_parser("catalogue", help="les effets ou les commandes du kit")
    c.add_argument("quoi", nargs="?", choices=("effets", "commandes"), default="effets")
    c.add_argument("mot", nargs="?", default="")
    c.set_defaults(fait=catalogue)
    c = q.add_parser("script", help="lancer un .jsx")
    c.add_argument("fichier")
    c.add_argument("--vers", help="enregistrer le projet ici")
    c.set_defaults(fait=script)
    c = q.add_parser("image", help="une image en PNG")
    c.add_argument("fichier")
    c.add_argument("--image", type=int, help="son numéro ; sinon l'image affichée")
    c.add_argument("--taille", type=int, default=100, help="en %%")
    c.add_argument("--compo")
    c.set_defaults(fait=image)
    c = q.add_parser("rendre", help="un film, une suite d'images ou le son")
    c.add_argument("fichier")
    c.add_argument("--format", default="MP4", choices=("MP4", "H265", "PRORES", "WEBM", "PNG", "SOUND"))
    c.add_argument("--images", default="PNG8", choices=("PNG8", "PNG16", "EXR16", "EXR32", "TIFF16", "JPEG"), help="avec --format PNG : la sorte d'images")
    c.add_argument("--taille", default="100", choices=("25", "50", "75", "100", "200"))
    c.add_argument("--bords", default="AUTO", choices=("AUTO", "VITE", "FIN"))
    c.add_argument("--moteur", default="AUTO", choices=("AUTO", "RAPIDE", "BLENDER"), help="qui calcule les images : le moteur 2D quand il le peut, ou toujours Blender")
    c.add_argument("--duree", default="COMP", choices=("COMP", "WORK"), help="toute la compo, ou la zone de travail")
    c.add_argument("--compo")
    c.set_defaults(fait=rendre)
    return p.parse_args(args)


if __name__ == "__main__":
    ordre = lire(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    ordre.fait(ordre)
