"""Reprendre des calques d'un autre projet : la même image, les mêmes clés, les liens entre eux, et rien d'autre ne reste dans le projet"""
GARDE = "Rond|Fond"
import sys, os, json, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import commun
import numpy as np
from bl_ext.user_default.nemo_kit import autre_projet as P, comp_lu, dossier, dossiers_lus, expr_commandes, expr_notes, folders, fx, units
from bl_ext.user_default.nemo_kit.footage import add_image, add_sound
A, T = bpy.ops.nemo_kit, units.T()
W_, H_ = 480, 270


def tout(nom, f):
    commun.sc = bpy.context.scene; rendu(nom, f); i = bpy.data.images.load(f"{OUT}/{nom}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"
    p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i); return p * 255


def poser(sorte, nom, x, y, e=1):
    A.add_layer(kind=sorte); o = bpy.context.object; o.name = nom; o.location.x, o.location.y = x, y; o.scale = (e, e, 1); return o


def branches(s): return [n for n in dossiers_lus.tree(s) if n[0] == "COLL" or n[1].type != "CAMERA"]


def nombre(): return {k: len(getattr(bpy.data, k)) for k in ("scenes", "objects", "collections", "meshes", "curves", "materials", "images", "node_groups", "actions", "sounds")}


def neuf():
    """Le projet ouvert : une compo, avec un calque du même nom que dans l'autre"""
    bpy.ops.wm.read_homefile(app_template=""); C = bpy.context
    if not C.scene.get("ak_compo"): A.comp_new(preset="CUSTOM", width=W_, height=H_, fps=25, seconds=2, comp_name="Ici")
    for o in [o for o in bpy.context.scene.objects if o.type != "CAMERA"]: bpy.data.objects.remove(o)
    A.comp_settings(preset="CUSTOM", width=W_, height=H_, fps=25, seconds=2, color=(0, 0, 0), mode="2D"); bpy.context.scene.eevee.taa_render_samples = 8; commun.sc = bpy.context.scene
    r = poser("RECT", "Rond", 9, 9); return r


try:
    os.makedirs(OUT + "/ailleurs/img", exist_ok=True); F = OUT + "/ailleurs/autre.blend"
    i = bpy.data.images.new("photo", 64, 36); a = np.ones((36, 64, 4), np.float32); a[..., 0] = np.linspace(0, 1, 64); a[..., 2] = .2; i.pixels.foreach_set(a.ravel()); i.filepath_raw = OUT + "/ailleurs/img/photo.png"; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)
    import wave
    with wave.open(OUT + "/ailleurs/img/son.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes((np.sin(np.arange(22050) * .1) * 9000).astype("<i2").tobytes())
    # l'autre projet : clés, effet, parent, expression, dossier, image rangée à côté du fichier, compo posée, son
    compo(W_, H_); C = bpy.context; C.scene.name = "Autre"
    A.comp_new(preset="CUSTOM", width=200, height=120, fps=25, seconds=2, comp_name="Petite"); petite = bpy.context.scene; poser("ELLIPSE", "Rond", 0, 0, .4); bpy.context.window.scene = bpy.data.scenes["Autre"]; C = bpy.context; S = C.scene
    o = poser("RECT", "Fond", -1.2, .4, .5); o.keyframe_insert("location", frame=1); o.location.x = 1; o.keyframe_insert("location", frame=20); fx.add(C, o, "glow")
    r = poser("ELLIPSE", "Rond", 0, -.7, .3); r.keyframe_insert("rotation_euler", frame=1); r.parent = o
    s = poser("RECT", "Suiveur", 1.5, -.9, .2); expr_commandes.put(s, "location", '[layer("Rond").position[0] + 60, value[1]]')
    add_image(C, OUT + "/ailleurs/img/photo.png"); p = C.object; p.location.y = 1; D = folders.new(C, [p], "Dossier photo")
    from bl_ext.user_default.nemo_kit import comp_layer
    k = comp_layer.place(C, petite); add_sound(C, OUT + "/ailleurs/img/son.wav"); C.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=F); bpy.ops.file.make_paths_relative(); bpy.ops.wm.save_mainfile(); ref = [tout(f"ref{f}", f) for f in (1, 10, 20)]; date = os.path.getmtime(F)
    neuf(); avant = nombre(); L = P.look(F)
    ok("regarder n'ajoute rien", nombre() == avant, (avant, nombre())); d = dict(L); ok("deux compos, les calques et leurs dossiers", set(d) == {"Autre", "Petite"} and {"Fond", "Rond.001", "Suiveur", "photo"} <= {q[1] for q in d["Autre"]} and sum(q[0] == "COLL" for q in d["Autre"]) == 2, d)
    # tout prendre
    q = A.other_layers("EXEC_DEFAULT", True, path=F, title="Autre"); C = bpy.context; S = C.scene; ok("repris", q == {"FINISHED"} and len(bpy.data.scenes) == avant["scenes"] + 1, [s.name for s in bpy.data.scenes])
    im = [tout(f"ici{f}", f) for f in (1, 10, 20)]; e = [float(np.abs(a - b).mean()) for a, b in zip(ref, im)]; ok("la même image à trois moments", max(e) < .3, e)
    r = next(o for o in S.objects if o.name.startswith("Rond") and o.parent and o.type != "MESH" or o.name == "Rond.001"); s = next(o for o in S.objects if o.name.startswith("Suiveur")); ok("l'expression suit le calque repris, pas son homonyme d'ici", any('"Rond"' not in q["t"] for q in expr_notes.recs(s).values()), [q["t"] for q in expr_notes.recs(s).values()])
    im = [i for i in bpy.data.images if "photo" in i.name]; ok("l'image se retrouve", len(im) == 1 and os.path.exists(bpy.path.abspath(im[0].filepath)), [i.filepath for i in im]); ok("le son aussi", [os.path.exists(bpy.path.abspath(o["ak_son"])) for o in S.objects if o.get("ak_son")] == [True] and bool(S.sequence_editor and len(S.sequence_editor.strips_all) == 1))
    ok("un dossier au nom de la compo", len([n for n in branches(S) if n[0] == "COLL"]) == 1 and len(branches(S)) == 2, [n[1].name for n in branches(S)]); ok("la compo posée montre toujours la sienne", [comp_lu.comp_of(o).name for o in S.objects if comp_lu.comp_of(o)] == ["Petite"])
    ok("l'autre projet n'est pas touché", os.path.getmtime(F) == date); G = OUT + "/ici.blend"; b = tout("avant", 10); bpy.ops.wm.save_as_mainfile(filepath=G); bpy.ops.wm.open_mainfile(filepath=G); e = float(np.abs(tout("apres", 10) - b).max()); ok("enregistré, rouvert : pareil", e < 3, e)
    # un seul calque
    neuf(); avant = nombre(); q = A.other_layers("EXEC_DEFAULT", True, path=F, title="Autre", names=json.dumps([["OBJ", "Rond.001"]])); S = bpy.context.scene; n = nombre()
    ok("un calque seul, et rien d'autre", q == {"FINISHED"} and len(branches(S)) == 2 and n["scenes"] == avant["scenes"] and n["objects"] == avant["objects"] + 1 and n["images"] == avant["images"] and n["collections"] == avant["collections"], (avant, n, [n[1].name for n in branches(S)]))
    neuf(); q = A.other_layers("EXEC_DEFAULT", True, path=F, title="Autre", names=json.dumps([["COLL", D.name if False else next(q[1] for q in d["Autre"] if q[0] == "COLL" and "photo" in q[1])]])); S = bpy.context.scene; ok("un dossier, avec son contenu", q == {"FINISHED"} and [len(n[2]) for n in branches(S) if n[0] == "COLL"] == [1], [n[1].name for n in branches(S)])
    # la compo entière
    neuf(); q = A.other_layers("EXEC_DEFAULT", True, path=F, title="Autre", where="NEW"); S = bpy.context.scene; ok("compo entière ajoutée et ouverte", q == {"FINISHED"} and S.name == "Autre" and "Petite" in bpy.data.scenes and len(bpy.data.scenes) == avant["scenes"] + 2, [s.name for s in bpy.data.scenes]); e = [float(np.abs(a - tout(f"neuve{f}", f)).mean()) for a, f in zip(ref, (1, 10, 20))]; ok("même image", max(e) < .3, e)
    v = OUT + "/vide.blend"; bpy.ops.wm.read_factory_settings(use_empty=True) if False else None
    try: P.look(OUT + "/absent.blend"); ok("fichier absent : dit", False)
    except ValueError as x: ok("fichier absent : dit", True, str(x))
except Exception:
    traceback.print_exc(); ok("ESSAI", False)
print("FIN")
