"""Google Fonts, dans la fenêtre : chercher, cliquer un nom, voir le texte changer, annuler, garder, défaire. Le faux Google est sur cette machine"""
GARDE = "Un|Deux"
import http.server, os, sys, tempfile, threading; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy
from bl_ext.user_default.nemo_kit import lettres, polices_google as G, polices_google_ui as U, rangement, sysfonts
Z = {"D": tempfile.mkdtemp(), "ligne": True}
rangement.dossier = lambda path="": (os.makedirs(os.path.join(Z["D"], path), exist_ok=True), os.path.join(Z["D"], path))[1]
U.en_ligne = lambda: Z["ligne"]                          # l'accès de Blender à Internet reste fermé
if not os.environ.get("VRAI_GOOGLE"):                    # avec : les vraies polices, pour regarder les images
    with open(sysfonts.find("dejavusans, arial")[0], "rb") as f: POLICE = f.read()
    class Faux(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            b = f"src: url({G.FICHIERS}s/x.ttf)".encode() if "/css2" in self.path else POLICE
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Faux); threading.Thread(target=srv.serve_forever, daemon=True).start()
    G.FEUILLE, G.FICHIERS = (f"http://127.0.0.1:{srv.server_port}/{k}" for k in ("css2", "f/"))

milieu = lambda: (lambda r: (r.x + r.width // 2, r.y + r.height * 2 // 3))(G_("VIEW_3D"))
def G_(k): return next(r for r in A(k).regions if r.type == "WINDOW")
def tape(t, **m): ev(*milieu(), t, "PRESS", **m); ev(*milieu(), t, "RELEASE", **m)
valide = lambda: tape("RET")
def ecrit(mot): return [lambda c=c: (ev(*milieu(), c.upper(), "PRESS", unicode=c), ev(*milieu(), c.upper(), "RELEASE")) for c in mot]
def ouvre():
    ev(*milieu())
    with vue(): bpy.ops.nemo_kit.google_font("INVOKE_DEFAULT")
def prep():
    for n, y in (("Un", 400), ("Deux", 700)):
        with vue(): bpy.ops.nemo_kit.add_layer(kind="TEXT")
        o = bpy.context.object; o.name, o.ak_y, o.data.body = n, y, f"Bonjour {n.lower()}"
    with vue(): T.pick(bpy.context, [O("Un"), O("Deux")]); bpy.context.view_layer.objects.active = O("Un"); bpy.ops.ed.undo_push(message="Essai")
def premier():
    """Un clic sur la première ligne de la liste"""
    r = U.S["cadre"]; clic(r.x + r.width * .35, r.y + r.height * float(os.environ.get("HAUT", ".74")))
def en_ecrivant():
    with vue():
        T.pick(bpy.context, [O("Un")]); bpy.context.view_layer.objects.active = O("Un"); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.font.move(type="TEXT_END")
        for _ in range(2): bpy.ops.font.move_select(type="PREVIOUS_CHARACTER")
def sort():
    with vue(): bpy.ops.object.mode_set(mode="OBJECT")
def style(*L):
    """Le menu des styles : la souris y va d'abord, comme une main"""
    def f():
        r = U.S["cadre"]; x, y = r.x + r.width * .6, r.y + r.height * .17; ev(x, y)
        for v in L: ev(x, y, "LEFTMOUSE", v)
    return f
porte = lambda n: [os.path.basename(O(k).data.font.filepath) for k in ("Un", "Deux")] == [n] * 2
fini = lambda: not U.S.get("travail") and U.S.get("police")
deroule([esc, prep, rien, shot("0_volet"), ouvre, *[rien] * 4, shot("1_ouverte"), *ecrit("lobster"), rien, valide, *[rien] * 3, shot("2_cherche"),
    premier, quand(fini, 3), *[rien] * 3, shot("3_essai"), lambda: ok("un clic : les deux textes choisis changent", porte("Lobster-Regular.ttf"), [O(k).data.font.filepath for k in ("Un", "Deux")]),
    lambda: tape("ESC"), *[rien] * 3, lambda: ok("Échap : l'ancienne police revient, rien ne reste", porte("<builtin>") and not U.S and len(bpy.data.fonts) == 1, ([(f.name, f.users, bpy.data.user_map(subset=[f])[f]) for f in bpy.data.fonts], O("Un").data.font, dict(U.S))),
    ouvre, *[rien] * 4, *ecrit("inter"), valide, *[rien] * 3, premier, quand(fini, 3), style(), rien, rien, style("PRESS"), rien, style("RELEASE"), rien, shot("4_styles"), lambda: tape("L"), *[rien] * 3, quand(fini, 3), *[rien] * 3, shot("4_leger"), valide, *[rien] * 4, shot("4_gardee"),
    lambda: ok("Entrée : elle est gardée, dans le projet", porte("Inter-Light.ttf") and not U.S and all(f.packed_file for f in bpy.data.fonts if f.filepath != "<builtin>"), (U.S, [f.filepath for f in bpy.data.fonts])),
    lambda: touche("Z", oskey=True), *[rien] * 4, lambda: ok("Cmd+Z revient à l'ancienne police", porte("<builtin>"), O("Un").data.font.filepath),
    en_ecrivant, *[rien] * 3, ouvre, *[rien] * 4, *ecrit("lobster"), valide, *[rien] * 3, premier, quand(fini, 3), *[rien] * 2, valide, *[rien] * 4,
    lambda: ok("pendant qu'on écrit : les lettres choisies seulement", [os.path.basename(q[2].filepath) for q in lettres.styles(O("Un")) if q[2]] == ["Lobster-Regular.ttf"] and porte("<builtin>") and sum(map(bool, lettres.marks(O("Un")))) == 2, (lettres.styles(O("Un")), lettres.marks(O("Un")))),
    sort, *[rien] * 4, shot("6_lettres"), lambda: Z.update(ligne=False), ouvre, *[rien] * 4, shot("5_hors_ligne"), lambda: ok("sans réseau : seulement celles de la machine", set(G.gardees(U.dossier())) == {"Lobster", "Inter"}),
    lambda: tape("ESC")])
