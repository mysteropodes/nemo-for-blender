"""À l'écran : le rendu part dans un second Blender, et l'on change le projet pendant ce temps. Fichier rendu d'après le projet du départ, attente, annulation, arrêt, reprise après une fermeture, image peinte, droit de calculer"""
import json, os, shutil, subprocess, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import rendu_fond as F, renders, moteur_2d
D = os.environ["AK_OUT"] + "/fond"; shutil.rmtree(D, ignore_errors=True); os.makedirs(D); P = {}
def pixel(f, n=0):
    """La couleur au milieu de l'image n d'un fichier"""
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-vf", f"select=eq(n\\,{n}),scale=32:18", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    i = (9 * 32 + 16) * 3; return tuple(b[i:i + 3])
def images(f): return int(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip().strip(",") or 0)
def rouge(c): return bool(c) and c[0] > 150 and c[1] < 90
def bleu(c): return bool(c) and c[2] > 150 and c[0] < 90
def export(nom, **k):                                  # par Blender : le moteur 2D (partie « chute ») aurait fini avant le geste suivant
    with vue(): return bpy.ops.nemo_kit.export("EXEC_DEFAULT", filepath=f"{D}/{nom}", **{"kind": "MP4", "moteur": "BLENDER", **k})
def pose():
    bpy.context.preferences.view.render_display_type = "NONE"; S().render.resolution_x, S().render.resolution_y = 320, 180; S().frame_end = 11; S().eevee.taa_render_samples = 4
    with vue(): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, 0, 0))
    P["o"] = bpy.context.object; P["o"].scale = (4, 4, 1)
def bleuit():
    with vue(): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT", color=(0, 0, 1))
    bpy.context.object.scale = (4, 4, 1)
def part():
    P["avant"], P["sale"], P["n"] = renders._keep(S()), bpy.data.is_dirty, bpy.data.filepath
    t = time.time(); r = export("un"); P["t"] = time.time() - t
    ok("l'export rend la main tout de suite", r == {"FINISHED"} and len(F.LOTS) == 1 and F.LOTS[0].tourne() and P["t"] < 3 and not renders.busy(), (r, round(P["t"], 1), F.LOTS))
    ok("ni les réglages de la compo ni le projet n'ont bougé", renders._keep(S()) == P["avant"] and (bpy.data.is_dirty, bpy.data.filepath) == (P["sale"], P["n"]) and "ak_rendu" not in S() and "ak_essai_pilote" not in S())
def second():
    bleuit(); export("un"); P["d"] = [l.d for l in F.LOTS]; P["deux"] = [l.t["liste"][0]["fichier"] for l in F.LOTS]
    ok("un second export attend son tour, sous un autre nom", len(F.LOTS) == 2 and not F.LOTS[1].parti() and len(set(P["deux"])) == 2, P["deux"])
libre = lambda: not F.LOTS
def bilan():
    a, b = P["deux"]
    ok("les deux films sont entiers", (images(a), images(b)) == (12, 12), (images(a), images(b)))
    ok("le premier garde le projet du départ, le second a le changement", rouge(pixel(a, 9)) and bleu(pixel(b, 9)), (pixel(a, 9), pixel(b, 9)))
    ok("fini : dossier de passage parti, bouton « Rendu terminé »", F.FIN.get("etat") == "DONE" and not any(map(os.path.exists, P["d"])), (F.FIN, P["d"]))
def pareil():
    S().frame_end = 2; export("fond", kind="PNG")
def pareil2():
    bpy.context.preferences.addons[F.__package__].preferences.rendu_fond = False; export("ici", kind="PNG")
def compare():
    bpy.context.preferences.addons[F.__package__].preferences.rendu_fond = True
    L = sorted(f for f in os.listdir(D) if f.endswith(".png")); lu = lambda f: open(D + "/" + f, "rb").read()
    px = lambda f: subprocess.run(["ffmpeg", "-v", "error", "-i", D + "/" + f, "-f", "rawvideo", "-"], capture_output=True).stdout
    ok("à part ou ici : les mêmes pixels", len(L) == 6 and all(px(a) == px(b) for a, b in zip(L[:3], L[3:])), L)
def file():
    S().frame_end = 8
    for k in ("fa", "fb"): renders.add(S(), f"{D}/{k}", "MP4")
    for q in S().ak_rendus: q.moteur = "BLENDER"         # le moteur 2D finirait avant l'annulation
    bpy.ops.ed.undo_push(message="file"); P["o"].location.x = .1; bpy.ops.ed.undo_push(message="bouge")
    with vue(): bpy.ops.nemo_kit.queue(do="RUN")
    ok("la file part en une fois", len(F.LOTS) == 1 and [q.state for q in S().ak_rendus] == ["NEXT", "NEXT"], [q.state for q in S().ak_rendus])
    from bl_ext.user_default.nemo_kit import panes; panes.show(bpy.context, "Rendu", "R")
def annule():
    with vue(): bpy.ops.ed.undo()
    ok("annuler pendant le rendu : la file dit toujours où il en est", "WAIT" not in [q.state for q in S().ak_rendus] and F.LOTS, [q.state for q in S().ak_rendus])
def file2():
    ok("la file est rendue", [q.state for q in S().ak_rendus] == ["DONE"] * 2 and images(D + "/fa.mp4") == images(D + "/fb.mp4") == 9, [(q.state, q.path) for q in S().ak_rendus])
def long():
    S().frame_end = 1100; S().ak_rendus.clear(); renders.add(S(), D + "/long", "MP4"); renders.add(S(), D + "/apres", "MP4")
    with vue(): bpy.ops.nemo_kit.queue(do="RUN")
avance_ = lambda: F.LOTS and F.LOTS[0].e["faites"] > 2
def arret():
    l = F.LOTS[0]; pid = l.t["pid"]; vu = os.path.isfile(D + "/long.mp4"); bpy.ops.nemo_kit.rendu_fond(do="STOP", lot=l.d)
    ok("arrêter : programme fermé, film commencé effacé, le reste en attente", vu and not F.vivant(pid) and not F.LOTS and not os.path.exists(D + "/long.mp4") and [q.state for q in S().ak_rendus] == ["STOP", "WAIT"], (vu, F.vivant(pid), [q.state for q in S().ak_rendus]))
def deux():
    S().frame_end = 11; renders.add(S(), D + "/chute_a", "MP4"); S().frame_end = 20000; renders.add(S(), D + "/chute_b", "MP4")      # assez long pour qu'une bonne carte n'ait pas fini avant la coupure
    with vue(): bpy.ops.nemo_kit.queue(do="RUN")
def coupe():
    """Le programme meurt pendant que le moteur 2D dessine, comme avec un pilote de carte graphique en défaut"""
    l = F.LOTS[0]; P["l"], P["debut"], P["a"] = l, l.e["debut"], os.path.getmtime(D + "/chute_a.mp4"); l.p.kill(); l.p.wait(20)
def repris(): l = F.LOTS and F.LOTS[0]; return not l or l.e["debut"] != P["debut"] and l.e["rang"] == 1 and l.e["faites"] > 1
def suite():
    l = P["l"]; ok("tombé dans le moteur 2D : un autre Blender reprend sans lui", bool(F.LOTS) and l.t.get("sans_2d") and l.tourne() and "fait tomber Blender" in open(l.d + "/journal.txt", encoding="utf-8").read(), l.t)
    ok("ce qui était fini ne se refait pas, le film coupé reprend sous le même nom", l.e["etats"] == ["DONE", "RUN"] and os.path.getmtime(D + "/chute_a.mp4") == P["a"] and l.e["fichiers"][1] == D + "/chute_b.mp4", l.e)
    l.p.kill(); l.p.wait(20)
def deux_fois(): ok("tombé une seconde fois : le rendu a échoué, sans recommencer", not F.LOTS and F.FIN.get("etat") == "FAIL", F.FIN)
def garde(): P["l"] = F.LOTS[0]
def rouvre():
    """Comme si Blender s'était fermé puis rouvert : le maître n'est plus là, son rendu continue"""
    l = P["l"]; F.LOTS.clear(); l.t["maitre"] = 2 ** 22 - 3; l.ecrit(); F.retrouve()
    ok("rouvert : le rendu parti est retrouvé", len(F.LOTS) == 1 and F.LOTS[0].p is None and F.LOTS[0].tourne(), F.LOTS)
def arret2():
    l = F.LOTS[0]; bpy.ops.nemo_kit.rendu_fond(do="STOP", lot=l.d)
fini = lambda: P["l"].p.poll() is not None
def balaye():
    F.retrouve(); ok("arrêté après la reprise : il s'est fermé de lui-même, son dossier est parti", P["l"].p.poll() == 3 and not os.path.exists(P["l"].d) and not F.LOTS, P["l"].p.poll())
def peinte():
    import numpy as np
    g = bpy.data.images.new("peinte", 8, 8); g.pixels.foreach_set(np.tile(np.array((0, 1, 0, 1), np.float32), 64)); g.update()
    nt = P["o"].active_material.node_tree; n = nt.nodes.new("ShaderNodeTexImage"); n.image = g; e = nt.nodes.new("ShaderNodeEmission"); nt.links.new(n.outputs[0], e.inputs[0]); nt.links.new(e.outputs[0], next(q for q in nt.nodes if q.type == "OUTPUT_MATERIAL").inputs[0])
    P["g"] = g; ok("une image peinte, pas enregistrée", g.is_dirty); S().frame_end = 2; export("peinte", kind="PNG")
def peinte2():
    c = pixel(D + "/peinte_0000.png"); ok("elle est dans le rendu, et reste telle quelle dans le projet", bool(c) and c[1] > 200 and c[0] < 60 and P["g"].is_dirty and P["g"].source == "GENERATED" and not P["g"].filepath, (c, P["g"].is_dirty, P["g"].source))
def droit():
    v = bpy.context.preferences.filepaths; ok("sans pilote en Python : le réglage de Blender", F.permis(S()) == (v.use_scripts_auto_execute and not bpy.app.autoexec_fail))
    d = P["o"].driver_add("rotation_euler", 2).driver; d.expression = "[0.0][0]"; ok("un calcul sûr ne demande aucun droit", not F._pilotes())
    f = D + "/droit.blend"; bpy.ops.wm.save_as_mainfile(filepath=f, copy=True); bpy.ops.wm.open_mainfile(filepath=f, use_scripts=True)
def droit2():
    d = next(o for o in S().objects if o.get("ak_calque")).driver_add("location", 2).driver; d.expression = "(0.0).real"
    ok("celui-ci en demande un, et le projet ouvert l'a", F._pilotes() and F.permis(S()) and "ak_essai_pilote" not in S(), bpy.app.autoexec_fail)
Q = {"travail": [pose, rien, rien, part, rien, second, quand(avance_, max=900), shot("pendant"), quand(libre, max=2000), rien, shot("fini"), bilan, pareil, quand(libre, max=900), pareil2, quand(lambda: not renders._now, n=5, max=900), compare],
     "file": [pose, rien, rien, file, *[rien] * 5, annule, quand(avance_, max=900), rien, rien, shot("file"), quand(libre, max=2000), file2, long, quand(avance_, max=900), arret],
     "reprise": [pose, rien, rien, long, quand(avance_, max=900), garde, rouvre, quand(avance_, max=900), arret2, quand(fini, max=600), balaye],
     "chute": [pose, rien, rien, deux, quand(lambda: F.LOTS and F.LOTS[0].e["rang"] == 1 and F.LOTS[0].e["moteur_2d"] and F.LOTS[0].e["faites"] > 2, max=900), coupe, quand(repris, max=900), suite, quand(libre, max=300), deux_fois],
     "peinte": [pose, rien, rien, peinte, quand(libre, max=900), peinte2, droit, rien, rien, rien, droit2]}[os.environ.get("PARTIE") or "travail"]
if os.environ.get("PARTIE") == "chute" and moteur_2d.bibliotheque() is None: Q = [lambda: print("INFO pas de moteur 2D sur cette machine : rien ne peut y tomber")]
deroule(Q)
