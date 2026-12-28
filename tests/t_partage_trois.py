"""Travailler à plusieurs, à trois : chacun bouge, dessine, range, renomme et commente au hasard, sans s'attendre ; quand tout se calme, les trois projets doivent être les mêmes. Trois Blender"""
import sys, os, random, subprocess, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import porte
from bl_ext.user_default.nemo_kit import comp_empreinte, dossiers_lus, comp_layer, folders, partage_colis as C, partage_empreinte as E, partage_messages as P, partage_session as PS, remarques as R, remarques_compo as RC
QUI = next((x for x in ("BEN", "ZOE") if x in sys.argv), "ANA"); D = os.path.join(OUT, "trois"); TOURS = 4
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
def detail(o):
    """Ce que lit l'empreinte, en clair : un écart dit alors où il est"""
    L, vrai = [], comp_empreinte.hashlib
    class H:
        @staticmethod
        def md5(b): L.append(b.decode()); return vrai.md5(b)
    comp_empreinte.hashlib = H
    try: h = E.calque(o)[0]
    finally: comp_empreinte.hashlib = vrai
    q = [h, *eval(L[0], {"nan": float("nan"), "inf": float("inf")})]
    if isinstance(q[-1], str): q[0] = q[-1] = ""        # le nom d'un dessin partagé n'est pas à comparer : son contenu l'est
    return q + ([E.lu(o.data), E._reglages(o.data)] if o.data is not None else [])       # le contenu en clair, pour voir ce qui diffère
def vu():
    """Tout ce qui doit être pareil partout"""
    out = {}
    for s in bpy.data.scenes:
        if s.get(E.PART):
            out[s[E.PART]] = {"arbre": C.feuille(s), "calques": {u: (o.name, C.valeurs(o), detail(o)) for u, o in sorted(E.suivis(s).items())}, "partages": {u: sorted(v for v, p in E.suivis(s).items() if p.data == o.data) for u, o in E.suivis(s).items() if o.data is not None}, "remarques": sorted((r["id"], r["texte"], r["fait"], r["efface"], sorted(q["texte"] for q in r["reponses"])) for r in RC.de(s))}
    return repr(out)
def ecarts(a, b, ou=""):
    """Ce qui n'est pas pareil : [(où, chez Ana, chez l'autre)]"""
    if a == b: return []
    if isinstance(a, dict) and isinstance(b, dict): return [x for k in {**a, **b} for x in ecarts(a.get(k), b.get(k), f"{ou}/{k}")]
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) == len(b): return [x for i, (p, q) in enumerate(zip(a, b)) for x in ecarts(p, q, f"{ou}/{i}")]
    return [(ou, a, b)]
def hasard(h, i):
    """Un geste au hasard"""
    s = bpy.context.scene; L = list(E.suivis(s).values()); o = h.choice(L); r = [r for r in RC.de(s) if not r["efface"]]; k = h.random()
    if k < .4: o.location.x, o.location.y = round(h.uniform(-3, 3), 3), round(h.uniform(-2, 2), 3)
    elif k < .55 and o.type == "CURVE": o.data.extrude = round(h.uniform(0, .3), 3); o.data.update_tag()
    elif k < .62: o.name = f"{QUI} {i}"
    elif k < .7 and len(L) < 14: bpy.ops.nemo_kit.add_layer(kind=h.choice(("RECT", "ELLIPSE", "NULL")))
    elif k < .75 and len(L) > 5: bpy.data.objects.remove(o)
    elif k < .8:
        libres = [x for x in L if x.parent is None and x.users_collection[0] == s.collection]
        if len(libres) > 3: folders.new(bpy.context, libres[:2], f"Groupe {QUI} {i}")
    elif k < .9 or not r: RC.pose(s, R.neuf(f"{QUI} {i}", 1, QUI))
    else: q = h.choice(r); RC.pose(s, R.change(q, fait=not q["fait"]) if h.random() < .5 else R.repond(q, QUI, f"{QUI} répond {i}"))
    bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message=f"geste {i}")
def travaille(tour):
    h = random.Random(f"{os.environ.get('GRAINE', '1')} {QUI} {tour}")
    for i in range(12): hasard(h, tour * 100 + i); tourne(h.choice((.02, .1, .4, .7)))
    for _ in range(h.choice((0, 1, 3)) if tour else 0): bpy.ops.ed.undo(); tourne(h.choice((0, .3)))
    if tour and h.random() < .4 and bpy.ops.ed.redo.poll(): bpy.ops.ed.redo(); tourne(.5)
if QUI == "ANA":
    os.makedirs(D, exist_ok=True); [os.remove(os.path.join(D, f)) for f in os.listdir(D)]
    compo(1280, 720); [bpy.ops.nemo_kit.add_layer(kind=k) for k in ("RECT", "ELLIPSE", "RECT", "ELLIPSE", "NULL", "RECT")]; tourne(.1); ses = PS.partage("Ana", box=False); dit("code", ses.codes["modifier"])
    autres = [subprocess.Popen([bpy.app.binary_path, "--background", "--python", os.path.abspath(__file__), "--", q]) for q in ("BEN", "ZOE")]
else: tourne(.5); PS.entre(QUI, lu("code")); tourne(60, lambda: PS.ouverte() is None or PS.ouverte().etat is not None)
dit("la " + QUI); [lu("la " + q) for q in ("ANA", "BEN", "ZOE")]; ok(f"{QUI} : les trois sont là", tourne(10, lambda: len(PS.ouverte().gens) == 3))
for tour in range(TOURS):
    travaille(tour); dit(f"fait {tour} {QUI}"); [lu(f"fait {tour} {q}") for q in ("ANA", "BEN", "ZOE")]; tourne(12); dit(f"vu {tour} {QUI}", vu()); V = {q: lu(f"vu {tour} {q}") for q in ("ANA", "BEN", "ZOE")}
    if QUI == "ANA":
        for q in ("BEN", "ZOE"):
            a, b = eval(V["ANA"]), eval(V[q]); ok(f"tour {tour} : Ana et {q} ont le même projet", a == b, ecarts(a, b)[:4])
    dit(f"suite {tour} {QUI}"); [lu(f"suite {tour} {q}") for q in ("ANA", "BEN", "ZOE")]
ok(f"{QUI} : personne n'est sorti", PS.ouverte() is not None and len(PS.ouverte().gens) == 3); dit("fin " + QUI); [lu("fin " + q) for q in ("ANA", "BEN", "ZOE")]
if QUI == "ANA": tourne(1); PS.arrete(); [a.wait(30) for a in autres]
else: tourne(1.5); PS.arrete()
