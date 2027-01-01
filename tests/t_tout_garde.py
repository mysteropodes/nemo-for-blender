"""Un projet qui se sert d'un peu de tout, enregistré, Blender fermé, puis rouvert deux fois : mêmes données, mêmes réglages, mêmes images. PARTIE : vide (fabrique), ou lit1, lit2 (le Blender d'après, lancé par l'essai)"""
import json, math, os, pickle, subprocess, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import bpy, numpy as np
import etat_projet as E
PART = os.environ.get("AK_LIT", ""); OUT = os.environ["AK_OUT"]; DOS = os.path.join(OUT, "projet"); os.makedirs(DOS, exist_ok=True); lieu = lambda n: os.path.join(DOS, n)
IMAGES = {"Principale": (30,), "Effets": (7,), "Modèles": (8,), "Plateau 3D": (20,), "Film": (40,)}


def images(passe):
    """{(compo, image): pixels}"""
    out = {}
    for nom, L in IMAGES.items():
        s = bpy.data.scenes.get(nom)
        if s is None: continue
        bpy.context.window.scene = s
        for f in L:
            s.frame_set(f); p = os.path.join(OUT, f"{passe}_{nom}_{f}.png"); r = s.render; r.filepath, r.image_settings.media_type = p, "IMAGE"; r.image_settings.file_format = "PNG"; bpy.ops.render.render(write_still=True)
            i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); out[nom, f] = a.reshape(i.size[1], i.size[0], 4) * 255; bpy.data.images.remove(i)
    return out


def note(passe):
    q = E.lis(); print("NOTE", passe, len(q[0]), flush=True)
    with open(os.path.join(OUT, passe + ".pickle"), "wb") as h: pickle.dump(q, h)


def relu(passe):
    with open(os.path.join(OUT, passe + ".pickle"), "rb") as h: return pickle.load(h)


if PART:                                                # un Blender tout neuf : il ouvre, note, enregistre, rend
    bpy.ops.wm.open_mainfile(filepath=lieu("un.blend" if PART == "lit1" else "deux.blend")); bpy.context.view_layer.update(); note(PART)
    if PART == "lit1": bpy.ops.wm.save_as_mainfile(filepath=lieu("deux.blend"))
    with open(os.path.join(OUT, PART + "_images.pickle"), "wb") as h: pickle.dump(images(PART), h)
    print("FIN " + PART, flush=True); sys.stdout.flush(); os._exit(0)

from commun import ok
exec(open(os.path.join(os.environ["AK_TESTS"], "t_gros_projet.py"), encoding="utf-8").read().split("t0 = time.time()")[0])
import commun, modeles_essai
from mathutils import Vector
from bl_ext.user_default.nemo_kit import comp, decor, decor_objets, donnees, edit_clips as ec, edit_film, edit_fondu as ef, edit_plan, edit_range as er, expose, footage, fx_feu_pose, fx_pile, langue, marques_calque, modele3d, palette, remarques, remarques_compo, sons_fournis, sound
B = bpy.data


def va(s): C.window.scene = s; commun.sc = s; globals()["sc"] = s
def neuve(nom, w=480, h=270, n=50, mode="2D"):
    s = B.scenes.new(nom); comp.setup(s, w, h, 25, n / 25, (.03, .03, .06), mode); s.eevee.taa_render_samples = 4; va(s); return s
def monte(f):
    try: f(); ok("fabriqué : " + f.__name__, True)
    except Exception: traceback.print_exc(); ok("fabriqué : " + f.__name__, False)
def principale():
    """Vidéo, dossiers, caches, textes, expressions, parents, rig, tracés, dessins 2D, modes de fusion, calques d'effets"""
    for g in (fond, video, grille, remappe, imbrique, matte, expressions, parents, membre, traces, dessin, modes, textes, divers): g()
    tri(); exprs.settle(); mp.now(sc)
def reglages():
    """Ce qui se règle autour des calques"""
    s = B.scenes["Principale"]; va(s); o = s.objects["Titre"]; T.pick(C, [o]); A.letters_gap(first=1, gap=-80)
    marques_calque.add(o, 12, "ici", 5, [.2, .4, .6]); m = s.timeline_markers.new("Refrain", frame=20); A.marker_tint(index=3) if A.marker_tint.poll() else None
    A.guide_edit("EXEC_DEFAULT", axis="x", unit="PC", percent=25, color=(1, 0, 0)); s.ak_tempo, s.ak_tempo_on = 96, True
    remarques_compo.pose(s, remarques.neuf("plus lent ici", 12, "Ana", traits=[{"points": [.1, .1, .5, .6]}])); comp.comp_camera(s).data.show_passepartout = False
    p = palette.new("Série", [("Corail", (1, .2, .05)), ("Nuit", (0, 0, .03))], "Client/Affiche"); q = lay("RECT", "Relié", x=-3, y=1, s=.05); palette.store().ak_palette_i = len(palette.every()) - 1; A.swatch(uid=palette.current().swatches[0].uid)
    with open(lieu("prix.csv"), "w", encoding="utf-8") as h: h.write("nom,prix\npomme,3\npoire,5\n")
    A.import_footage(filepath=lieu("prix.csv")); t = lay("TEXT", "Prix", x=3, y=2, s=.2); print("TABLE", expr_commandes.put(t, exprs.TEXT, 'footage("prix.csv").dataValue([1, 1])'))
    print("EXPOSE", expose.add(s, [(s.objects["Rang"], "location", "")], "Place du carré")); tri()
def effets():
    """Les fractales, le feu, la pluie et des effets dosés"""
    s = neuve("Effets", n=9)
    for n, k in enumerate(("fractale", "newton", "fracgeo", "apollon", "bruit")):
        o = lay("RECT", "Fractale " + k, x=-1.8 + n * .9, y=.8, s=.14); i = effet(o, k); q = fx.prop(i, fx.FX[k][3][0][0])
    o = B.objects["Fractale fractale"]; q = fx.prop(1, "zoom")
    for f, v in ((1, 0.0), (9, 3.0)): o[q] = v; o.keyframe_insert(f'["{q}"]', frame=f)
    o = lay("RECT", "Torche", (.3, .2, .1), y=-.9, s=.1); i = fx.add(C, o, "feu")
    for k, v in (("finesse", 0), ("avance", .6)): o[fx_pile.prop(i, k)] = float(v)
    fx.rebuild(o); C.view_layer.update(); fx_feu_pose.calcule(o, i); ok("le feu est calculé", not fx_feu_pose.a_refaire(o, i))
    o = lay("RECT", "Néon", (.9, .2, .6), x=1.6, y=-.7, s=.12); effet(o, "neon"); A.fx_dosage(do="POSE", i=1); o["fx1_effet"] = 40.0; A.fx_dosage(do="ZONE", i=1, genre=1); tri()
def modeles():
    """Deux modèles 3D importés, avec une ambiance et une lampe"""
    neuve("Atelier"); modeles_essai.objets(DOS); modeles_essai.plie(DOS); q = sc; neuve("Modèles", 320, 180, 20, "3D"); comp.drop_scene(q); lay("SOLID", "Mur", (.1, .2, .4)); comp.deepen(sc)
    for n, x in (("objets.glb", -.6), ("plie.glb", .9)):
        if os.path.exists(lieu(n)): o = modele3d.ajoute(C, lieu(n))[0]; o.location.x += x; o.keyframe_insert("location", frame=1); o.location.y += .2; o.keyframe_insert("location", frame=15)
    A.ambiance(nom="sunset"); tri()
def plateau():
    """Une scène 3D de l'utilisateur, montrée dans une compo, avec une expression sur un de ses objets"""
    s = B.scenes.new("Route"); me = B.meshes.new("Cube"); me.from_pydata([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    def pose(n, d, l): o = B.objects.new(n, d); o.location = l; s.collection.objects.link(o); return o
    k3 = pose("Caisse", me, (0, 0, 1)); l = B.lights.new("Lampe 3D", "POINT"); l.energy = 500; pose("Lampe 3D", l, (3, -3, 6)); cam = pose("Oeil", B.cameras.new("Oeil"), (1, -12, 2)); cam.rotation_euler = (1.5, 0, .1); s.camera = cam; s.render.fps = 25; s.frame_start, s.frame_end = 0, 49
    neuve("Plateau 3D", 240, 136); k = decor.poser(sc, s); decor_objets.lignes(sc); decor_objets.ouvre(k, True); print("EXPR3D", expr_commandes.put(k3, "location", "[time, value[1], value[2] + 2]"))
    o = lay("TEXT", "Étiquette", s=.3); tri()
def montage():
    """Edit : un bac à sable avec deux montages reliés qui font un film, des sons, une image et une note de côté"""
    def img(n, c): p = lieu(n + ".png"); i = B.images.new(n, 160, 90); i.generated_color = c; i.filepath_raw, i.file_format = p, "PNG"; i.save(); B.images.remove(i); return B.images.load(p)
    a = neuve("Un", 160, 90); a[ec.MONTAGE] = 1; rouge, vert = img("rouge", (1, 0, 0, 1)), img("vert", (0, 1, 0, 1))
    with ef.geste(C, a): ec.pose(C, rouge, a.frame_start, 1)
    b = ec.nouveau(a, "Deux"); va(b); son = next(os.path.join(r, n) for r, _d, L in os.walk(os.path.dirname(sons_fournis.__file__)) for n in L if n.startswith("cloche."))
    with ef.geste(C, b): ec.pose(C, vert, b.frame_start, 1)
    with ef.geste(C, b): ec.pose(C, B.sounds.load(son), b.frame_start, 1)
    c = next(c for c in ec.lis(b).clips if c.son); print("SON", c.nom); P1, P2 = er.montage(a, 50, 90), er.montage(b, 700, 90); p = er.mesure(); z = p.englober([P1, P2], set()); z["n"] = "Film"; p.relier(P1["id"], P2["id"], "pousse")
    er.carte(vert, z["x"] + 60, z["y"] + z["h"] + 200); d = er.lis(); d["notes"].append({"id": edit_plan.neuf(d, "n"), "x": 20, "y": 900, "w": 200, "h": 80, "t": "à essayer plus tard"}); er.ecris(); edit_film.accorde(); f = edit_film.scene_de(z); print("FILM", f.name); f.eevee.taa_render_samples = 1


compo(480, 270, (.02, .02, .02)); sc.name = "Principale"; sc.frame_end = 74; sc.render.use_motion_blur = False
bpy.ops.wm.save_as_mainfile(filepath=lieu("un.blend"))     # le feu range ses images à côté du projet
for g in (principale, effets, modeles, plateau, montage, reglages): monte(g)
ok("cinq compos à regarder", all(n in B.scenes for n in IMAGES), [s.name for s in B.scenes]); C.view_layer.update()
tri(); ref = images("avant"); va(B.scenes["Principale"]); sc.frame_set(7); C.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=lieu("un.blend")); C.view_layer.update()     # le premier enregistrement pose ce que le kit remettait à plus tard ; les images, elles, datent d'avant lui
note("avant"); bpy.ops.wm.save_as_mainfile(filepath=lieu("un.blend")); C.view_layer.update(); note("garde")
bpy.ops.wm.read_homefile(use_empty=True)                     # « fermé » : et la mémoire revient à ceux qui le rouvrent
for p in ("lit1", "lit2"):
    r = subprocess.run([bpy.app.binary_path, "-b", "--python-exit-code", "3", "--python", os.path.abspath(__file__)], env={**os.environ, "AK_LIT": p}, capture_output=True, text=True, errors="replace"); ok(p + " : ouvert dans un Blender neuf", "FIN " + p in r.stdout, r.stdout[-1500:] + r.stderr[-1500:])
def compare(nom, a, b):
    (x, seuls), (y, _s) = relu(a), relu(b); L = E.ecarts(x, y); ok(f"{nom} : {len(x)} données et réglages comparés, aucun écart", not L, (len(L), L[:12]))
    with open(os.path.join(OUT, f"ecarts_{a}_{b}.txt"), "w", encoding="utf-8") as h: h.write("\n".join(map(str, L)) + f"\n\nsans usage, {a} :\n" + "\n".join(seuls))
compare("enregistrer ne change rien au projet ouvert", "avant", "garde"); compare("rouvert", "garde", "lit1"); compare("enregistré et rouvert encore", "lit1", "lit2")
for p in ("lit1", "lit2"):
    with open(os.path.join(OUT, p + "_images.pickle"), "rb") as h: I = pickle.load(h)
    for k, a in ref.items(): d = np.abs(a - I[k]).max(2); ok(f"{p} : même image, {k[0]} {k[1]}", float(d.max()) <= 2, (float(d.max()), int((d > 2).sum())))
