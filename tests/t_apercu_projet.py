"""L'aperçu d'un vrai projet, donné par USAGE_PROJET=<fichier.blend> : dans chaque compo, l'image de nos moteurs est celle de Blender, telle quelle puis avec un modèle 3D posé devant. USAGE_COMPO=<début du nom> : seulement ces compos-là. USAGE_IMAGES=<combien> : images par compo, 3 sinon. Travaille sur une copie. Sans projet donné, rien à faire"""
import os, shutil, sys, tempfile, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
import modeles_essai
from bl_ext.user_default.nemo_kit import apercu_moteur as AM, modele3d
N = int(os.environ.get("USAGE_IMAGES", 3)); PROJET, SEUL, V = os.environ.get("USAGE_PROJET"), os.environ.get("USAGE_COMPO", ""), {"faux": [], "barre": [], "moteur": 0, "blender": {}}
comps = lambda: [s for s in bpy.data.scenes if s.get("ak_compo") and "ak_scene_fx" not in s]
def ouvre():
    d = os.path.join(OUT, "copie"); shutil.copytree(os.path.dirname(PROJET), d, ignore=lambda q, L: [n for n in L if n.endswith((".mp4", ".zip")) or n.endswith(".blend") and n != os.path.basename(PROJET)], dirs_exist_ok=True)
    m = tempfile.mkdtemp(); modeles_essai.objets(m); C["glb"] = m + "/objets.glb"; bpy.ops.wm.open_mainfile(filepath=os.path.join(d, os.path.basename(PROJET)), load_ui=False); AG.reglages().apercu = True; AG.REPOS = 1e9; C["compos"] = [s.name for s in comps() if s.name.startswith(SEUL)]
def va(n, avec):
    W().scene = bpy.data.scenes[n]
    if avec:
        try: o, _ = modele3d.ajoute(bpy.context, C["glb"])
        except RuntimeError as e: print("INFO", n, "+ 3D : le kit refuse,", e, flush=True); return False      # une compo qui montre une scène 3D
        o.keyframe_insert("rotation_euler", frame=S().frame_start); o.rotation_euler.z = 3; o.keyframe_insert("rotation_euler", frame=S().frame_end)
    return True
def regarde(n, avec):
    recadre(); calme(); s = S(); q = n + (" + 3D" if avec else ""); memoire(q); a, b = s.frame_start, s.frame_end; F = [a + (b - a) * (2 * k + 1) // (2 * N) for k in range(N)]
    L = []; f0 = AM.prend; AM.prend = lambda *z: (lambda t: (L.append(t is not None), t)[1])(f0(*z)); t = time.perf_counter(); g = prises(F, 8); t = time.perf_counter() - t; AM.prend = f0
    if not g: V["barre"].append(q); print("INFO", q, "pas d'aperçu", flush=True); return True
    if not any(L) and not AM.raison(s) and C.get("fois", 0) < 25: C["fois"] = C.get("fois", 0) + 1; return False      # nos moteurs s'ouvrent à côté : on repasse
    C["fois"] = 0
    if carte() is None: V["barre"].append(q)
    if not any(L): V["blender"][q] = AM.raison(s); print("INFO", q, "dessinée par Blender :", AM.raison(s), flush=True); return True
    V["moteur"] += 1; AG.reglages().apercu_moteur = False; u = time.perf_counter(); v = prises(F, 8); u = time.perf_counter() - u; AG.reglages().apercu_moteur = True
    print("INFO TEMPS", q, "moteurs", round(t * 1000 / N), "ms par image, ouvertures comprises, Blender", round(u * 1000 / N), "; laissées à Blender :", [f for f, x in zip(F, L) if not x], AM.raison(s), flush=True)
    for f in F:
        d = np.abs(g[f] - v[f]).max(2); net = float(np.abs(flou((g[f] - v[f]) / 255, 9)).max() * 255); bon = d.mean() < 4 and net < 40 and (d > 32).mean() < .02
        print("INFO", "pareille" if bon else "AUTRE", q, f, "moyen", round(float(d.mean()), 2), "lissé", round(net, 1), "> 32 :", round(float((d > 32).mean() * 100), 2), "%", flush=True)
        if not bon: V["faux"].append((q, f)); garde_image(f"{q}_{f}_moteur", g[f]); garde_image(f"{q}_{f}_blender", v[f])
    return True
def suite():
    """Les étapes se connaissent une fois le projet ouvert : une compo par passage"""
    L = C.setdefault("reste", [(n, a) for a in (False, True) for n in C["compos"]]); k = C.get("temps", 0); C["temps"] = k + 1
    if not L: return True
    if C.get("posee") != L[0]:
        if va(*L[0]): C["posee"] = L[0]
        else: L.pop(0)
    elif k % 4 == 3 and regarde(*L[0]): L.pop(0)
    return False
def bilan():
    print("INFO par Blender", V["blender"], flush=True); ok("chaque image de nos moteurs est celle de Blender", not V["faux"], V["faux"]); ok("nos moteurs ont servi", V["moteur"] > 0, V["moteur"]); ok("chaque compo garde ses images (barre verte)", not V["barre"], V["barre"])
lance([ouvre, rien, rien, quand(suite, 1, 3000), bilan] if PROJET else [lambda: ok("aucun projet donné : rien à comparer", True)], .2)
