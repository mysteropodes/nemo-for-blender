"""Travailler à plusieurs dans le bac à sable d'Edit : enfermer les montages dans un film. Chacun garde ses plans, une seule fois, et le film est le même chez tous. Trois Blender"""
import sys, os, random, subprocess, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import porte
from bl_ext.user_default.nemo_kit import comp_layer, edit_clips as ec, edit_film, edit_fondu as ef, edit_plan as plan, edit_range as er, partage_bac as B, partage_bac_sur as BS, partage_empreinte as E, partage_messages as PM, partage_session as PS
QUI = next((x for x in ("BEN", "ZOE") if x in sys.argv), "ANA"); D = os.path.join(OUT, "bac_film"); TOUS = ("ANA", "BEN", "ZOE")
def tourne(t, cond=None):
    fin, veille = time.time() + t, 0
    while time.time() < fin:
        PS._horloge(); time.sleep(.01)
        if time.time() - veille > .3: veille = time.time(); comp_layer.settle(bpy.context.scene)
        bpy.context.view_layer.update()
        if os.path.exists(os.path.join(D, "mort")): os._exit(1)
        if cond and cond(): return True
    return cond() if cond else True
def dit(n, x="1"):
    p = os.path.join(D, n); f = open(p + ".part", "w", encoding="utf-8"); f.write(x); f.close(); os.replace(p + ".part", p)
def lu(n, t=90):
    p = os.path.join(D, n)
    if not tourne(t, lambda: os.path.exists(p)): raise RuntimeError("rien reçu : " + n)
    return open(p, encoding="utf-8").read()
def _mort(*a):
    import traceback; traceback.print_exception(*a); print("RESULTAT ECHEC arrêt", QUI, a[1], flush=True); dit("mort"); os._exit(1)
sys.excepthook = _mort
def ensemble(n, x="1"): dit(n + QUI, x); return {q: lu(n + q) for q in TOUS}
def montre(x): return x[E.PART] if isinstance(x, bpy.types.Scene) else er.nom(x)
def vu():
    """Le plan, sans regarder l'ordre des listes"""
    er.oublie(); d = er.lis(); return repr({o["id"]: (sorted(o.items()), montre(x) if (x := er.cible(o["id"])) else None) for L in plan.GENRES.values() for o in d[L]})
def dico(s): return dict(sorted(eval(s).items()))
def pareils(n):
    ensemble("fini " + n); tourne(4); V = ensemble(n, vu()); a = dico(V["ANA"])
    if QUI == "ANA":
        for q in ("BEN", "ZOE"): b = dico(V[q]); ok(f"{n} : Ana et {q} ont le même bac à sable", a == b, [(i, a.get(i), b.get(i)) for i in {**a, **b} if a.get(i) != b.get(i)][:3])
    return a
def pas(n): er.ecris(); bpy.ops.ed.undo_push(message=n)
def film(nom, c):
    p = os.path.join(D, nom); subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={c}:s=64x36:r=25:d=2", "-pix_fmt", "yuv420p", p], check=True); return bpy.data.images.load(p)
def plans(s): return [(c.k.name.split(".")[0], c.a, c.b, c.piste) for c in ec.lis(s).clips]
def etat():
    """Les plans de chaque montage, et le film de la zone"""
    ec.sale(); d = er.lis(); return repr({o["id"]: sorted(plans(er.cible(o["id"]))) for o in d["edits"] + d["zones"] if er.cible(o["id"]) is not None})
def compare(n, combien):
    ensemble("fini " + n); tourne(5); V = ensemble(n, etat()); e = eval(V[QUI]); print(QUI, n, e, flush=True)
    ok(f"{QUI} : {n}, chaque montage a ses plans, une seule fois", [len(e[o["id"]]) for o in er.lis()["edits"]] == combien, e)
    if QUI == "ANA": ok(n + " : tout le monde voit la même chose", eval(V["ANA"]) == eval(V["BEN"]) == eval(V["ZOE"]), V)
if QUI == "ANA":
    os.makedirs(D, exist_ok=True); [os.remove(os.path.join(D, f)) for f in os.listdir(D)]
    compo(640, 360); S = bpy.context.scene; S.name = "Un"; S[ec.MONTAGE] = 1; er.montage(S, 0, 0)
    with ef.geste(bpy.context, S): ec.pose(bpy.context, film("a.mp4", "red"), S.frame_start, 1); ec.pose(bpy.context, film("b.mp4", "green"), S.frame_start + 50, 1)
    pas("plan"); tourne(.1); ses = PS.partage("Ana", box=False); dit("code", ses.codes["modifier"])
    autres = [subprocess.Popen([bpy.app.binary_path, "--background", "--python", os.path.abspath(__file__), "--", q]) for q in ("BEN", "ZOE")]
else: tourne(.5); PS.entre(QUI, lu("code")); tourne(60, lambda: PS.ouverte() is None or PS.ouverte().bac is not None)
ensemble("la "); ok(f"{QUI} : les trois sont là", tourne(10, lambda: len(PS.ouverte().gens) == 3)); s = PS.ouverte()
# Ben et Zoé montent chacun leur partie
if QUI != "ANA":
    n = ec.nouveau(bpy.data.scenes["Un"], "Partie " + QUI); n.name = "Partie " + QUI; er.montage(n, 400, 0 if QUI == "BEN" else 300); bpy.context.window.scene = n
    with ef.geste(bpy.context, n): ec.pose(bpy.context, film(QUI + "1.mp4", "blue"), n.frame_start, 1); ec.pose(bpy.context, film(QUI + "2.mp4", "white"), n.frame_start + 50, 1)
    pas("partie")
tourne(8); compare("chacun sa partie", [2, 2, 2])
# Ana relie, et enferme le tout dans un film
if QUI == "ANA":
    d = er.lis(); e = {er.cible(o["id"]).name: o["id"] for o in d["edits"]}; p = plan.Plan(d, {}, {}, {}); p.relier(e["Un"], e["Partie BEN"], "fondu", 1); p.relier(e["Partie BEN"], e["Partie ZOE"], "iris", 1)
    d["zones"].append({"id": plan.neuf(d, "z"), "n": "Film", "x": -50, "y": -50, "w": 1500, "h": 900, "compo": 1}); er.ecris(); edit_film.accorde(); pas("film")
tourne(6); compare("un seul film", [2, 2, 2])
# Zoé raccourcit un plan de Ben : il change une fois, partout, dans le film aussi
if QUI == "ZOE":
    n = bpy.data.scenes["Partie BEN"]; bpy.context.window.scene = n
    with ef.geste(bpy.context, n): c = next(c for c in ec.lis(n).clips if c.k.name.startswith("BEN2")); ec.borne(n, c, c.a, c.b - 20)
    pas("rogne")
tourne(6); compare("un plan raccourci", [2, 2, 2]); e = eval(etat()); ok(f"{QUI} : le plan raccourci l'est ici aussi", any(q[0] == "BEN2" and q[2] == 79 for L in e.values() for q in L), e)
if QUI == "ANA":
    m = bpy.data.materials.new("Menée"); m.use_nodes = True; k = m.node_tree.nodes.new("ShaderNodeRGB").outputs[0]; k.driver_add("default_value", 0).driver.expression = "frame / 100"; h = [E.lu(m)]
    k.default_value[0] = .7; h.append(E.lu(m)); k.default_value[1] = .3; h.append(E.lu(m)); ok("ce qu'un pilote mène ne compte pas, le reste de la couleur compte", h[0] == h[1] != h[2], h); bpy.data.materials.remove(m)
noms = sorted(x.name for x in bpy.data.objects if "version de" in x.name); ok(f"{QUI} : personne n'a de version à part", not noms, noms)
ensemble("fin ")
if QUI == "ANA": tourne(1); PS.arrete(); [x.wait(30) for x in autres]
else: tourne(1.5); PS.arrete()
