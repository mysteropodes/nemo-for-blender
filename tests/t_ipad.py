"""Ce qui change sur iPad. Partout : machine.py et natif.py lus à part, en se faisant passer pour un iPad. Dans un faux iPad (faux_ipad.py), le kit entier"""
import os, subprocess, sys, tempfile, zipfile, importlib.util; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import machine as M, ipad, js, natif, rendu_fond, roto_moteur, updates
KIT = os.path.dirname(M.__file__); garde = dict(os.environ), dict(sys.modules), list(sys.meta_path)
def lu(nom):
    s = importlib.util.spec_from_file_location(nom, os.path.join(KIT, nom + ".py")); m = importlib.util.module_from_spec(s); sys.modules[nom] = m; s.loader.exec_module(m); return m
class Sans:
    def find_spec(nom, *_a):
        if nom.split(".")[0] in {"ctypes", "_ctypes"}: raise ModuleNotFoundError(nom)
d = os.path.realpath(tempfile.mkdtemp())
try:
    os.environ.update(NEMO_KIT_MACHINE="ios", HOME=d); os.makedirs(d + "/Documents")
    for n in [n for n in sys.modules if n.split(".")[0] in {"ctypes", "_ctypes"}]: del sys.modules[n]
    sys.meta_path.insert(0, Sans); N = lu("natif"); P = lu("machine"); C = N.C
    ok("reconnu", (P.IPAD, P.APPLE, P.MAC, P.WIN, P.CMD) == (True, True, False, False, "oskey"))
    ok("sans ctypes : tout se déclare", not N.LA and isinstance(C.Structure, type) and (C.c_uint32 * 2) is C.c_uint32 and C.CFUNCTYPE(None, C.c_void_p)(1) is not None)
    r = []
    for f in (C.CDLL, C.cdll.LoadLibrary):
        try: f("x")
        except OSError: r.append(1)
    ok("sans ctypes : rien ne s'ouvre, avec une erreur attendue", r == [1, 1] and not hasattr(C, "windll"))
    ok("bureau et documents : le dossier de l'app", P.desktop() == P.documents() == d + "/Documents", (P.desktop(), P.documents()))
    ok("dossiers des scripts", set(P.places()) == set(M.places()) and P.places()["trash"].startswith(d + "/Documents/"))
    p = d + "/essai.txt"
    for t in "ab": open(p, "w").write(t); P.trash(p)
    L = sorted(os.listdir(P.places()["trash"])); ok("corbeille : rien n'est perdu", L == ["essai 2.txt", "essai.txt"] and not os.path.exists(p), L)
    ok("pas de programme : ni ffmpeg ni ouverture d'un fichier", P.ffmpeg() is None and not P.launch(d) and P.words("Cmd+D") == "Cmd+D")
finally:
    os.environ.clear(); os.environ.update(garde[0]); sys.meta_path[:] = garde[2]
    for n in ("natif", "machine"): sys.modules.pop(n, None)
    sys.modules.update(garde[1])
ok("les commandes qui demandent un programme le disent, ailleurs elles se taisent", bool(ipad.sans_programme("X")) == M.IPAD)
OUTILS = os.path.join(os.path.dirname(os.path.abspath(os.environ["AK_TESTS"])), "outils"); q = os.path.join(d, "petit.zip")
with zipfile.ZipFile(q, "w") as z:
    for n, t in {"blender_manifest.toml": 'version = "1.2.3"\nplatforms = ["windows-x64"]\nlicense = ["x"]\n', "__init__.py": "from .a import V\n", "a.py": "V = 7\n", "moteurs/m.dll": "x"}.items(): z.writestr(n, t)
subprocess.run([sys.executable if "python" in os.path.basename(sys.executable) else "python3", os.path.join(OUTILS, "paquet_ipad.py"), q, d], check=True)
with zipfile.ZipFile(os.path.join(d, "nemo_kit-1.2.3-ipad.zip")) as z: L = sorted(z.namelist()); z.extractall(os.path.join(d, "petit_kit"))
ok("paquet : trois fichiers, car certains Blender pour iPad mettent une minute à en poser mille", L == ["__init__.py", "blender_manifest.toml", "contenu.zip"], L)
sys.path.insert(0, d); import petit_kit; L = sorted(os.listdir(os.path.join(d, "petit_kit"))); sys.path.remove(d)
ok("paquet : le premier départ déplie le kit et le lance", petit_kit.V == 7 and "contenu.zip" not in L and "a.py" in L and "moteurs" not in L, L)
if M.IPAD:
    ok("rendu ici, pas dans un second Blender", not rendu_fond.voulu())
    ok("mise à jour à la main", updates.url() == "" and not updates.allowed() and updates.HERE == "ios-arm64", updates.HERE)
    ok("détourage : dit pourquoi", "iPad" in roto_moteur.pret(), roto_moteur.pret())
print("FIN")
