"""Outils communs aux tests avec fenêtre : clics et touches simulés, repérage des lignes de la timeline."""
import bpy, os, sys, time, traceback, math
W = lambda: bpy.context.window_manager.windows[0]
S = lambda: W().scene
OUT = os.environ["AK_OUT"]; R = {}
sys.path.append(os.path.dirname(__file__))
from bl_ext.user_default.nemo_kit import machine, skin, units
T = units.T()
A = lambda k: next(a for a in W().screen.areas if a.type == k)
G = lambda k, r: next(x for x in A(k).regions if x.type == r)
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
def logiciel():
    """Pas de carte graphique : le processeur dessine à sa place, dix à cent fois plus lentement. AK_LOGICIEL=1 : faire comme si, pour rejouer ici ce qui échoue là-bas"""
    import gpu; return bool(os.environ.get("AK_LOGICIEL")) or any(m in gpu.platform.renderer_get().lower() for m in ("llvmpipe", "softpipe", "lavapipe", "swiftshader", "basic render"))
def mac_loue():
    """Un Mac virtuel (GitHub) : trois cœurs et une carte graphique partagés. L'image y est juste, la vitesse n'y dit rien : elle se mesure sur un vrai Mac"""
    import subprocess; return sys.platform == "darwin" and subprocess.run(["sysctl", "-n", "hw.model"], capture_output=True, text=True).stdout.startswith("VirtualMac")
CALME = [None, 0]
def prete():
    """L'écran d'un Mac virtuel est plus petit que la fenêtre d'essai : elle s'ouvre à 1024 points et taille.py l'agrandit deux secondes après. L'essai attend qu'elle soit posée, puis part de la disposition d'origine"""
    if CALME[0] is None: CALME[0] = mac_loue()
    if not CALME[0]: return True
    from bl_ext.user_default.nemo_kit import dispositions, docking, etapes
    CALME[1] = CALME[1] + 1 if (W().width, W().height) == (1800, 1100) and not etapes.occupe() else 0
    if CALME[1] < 10: return False
    if CALME[0] == "posée": CALME[0] = False; return True
    docking.commit(dispositions.usine(), save=False); CALME[:] = "posée", 0; return False
def vite(n, c, i=""):
    """Une mesure de temps : sans carte graphique, un dépassement ne dit rien du kit. Il se compte à part, il ne disparaît pas"""
    if not c and logiciel(): print("A PART", n, "| trop lent ici, sans carte graphique :", i, flush=True)
    elif not c and mac_loue(): print("A PART", n, "| trop lent sur ce Mac virtuel, à mesurer sur un vrai :", i, flush=True)
    else: ok(n, c, i)
def simule(w, oskey=False, **m):
    """Une touche ou un geste. Les essais disent Cmd : ailleurs que sur Mac, c'est Ctrl"""
    if oskey: m[machine.CMD] = True
    w.event_simulate(**m)
def ev(x, y, t="MOUSEMOVE", v="NOTHING", **m): simule(W(), type=t, value=v, x=int(x), y=int(y), **m)
def clic(x, y, t="LEFTMOUSE", **m): ev(x, y, **m); ev(x, y, t, "PRESS", **m); ev(x, y, t, "RELEASE", **m)
def commande(x, y, k):
    """Cmd et une touche, puis la main lâche Cmd : sans cela, le geste suivant la garderait"""
    clic(x, y, k, oskey=True); ev(x, y, {"oskey": "OSKEY", "ctrl": "LEFT_CTRL"}[machine.CMD], "RELEASE")
def touche(k, ou="VIEW_3D", **m):
    r = G(ou, "WINDOW"); clic(r.x + r.width // 2, r.y + r.height // 2, k, **m)
def ligne(nom, p=None):
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r):
        rows, subs, *_ = T.rows(bpy.context, r)
    q = [(y0, y1) for _i, o, y0, y1 in rows if o.name == nom] if p is None else [(s[2], s[3]) for s in subs if s[0].name == nom and s[1] == p]
    y = sum(q[0]) / 2
    if not T.px(20) < y < r.height: print("HORS VUE", nom, p, round(y), r.height, flush=True)       # un clic là ne toucherait rien
    return r.x, r.y + y
def col(nom, x, p=None, **m):
    x0, y = ligne(nom, p); clic(x0 + T.px(x), y, **m)
O = lambda n: bpy.data.objects[n]
def photo(q):
    """Une capture de la fenêtre dans le fichier q. L'image lue peut être celle d'avant : on dessine et on relit. Sans carte graphique, elle a parfois plusieurs dessins de retard : on relit jusqu'à trois images pareilles"""
    import hashlib, time
    lent, L = logiciel(), []
    for _ in range(14 if lent else 3):
        bpy.ops.screen.screenshot(filepath=q)
        L.append(hashlib.md5(open(q, "rb").read()).digest())
        if lent and len(L) > 4 and len(set(L[-3:])) == 1: break
        if len(L) < (14 if lent else 3):
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
            if lent: time.sleep(.15)
def shot(n):
    def f():
        with bpy.context.temp_override(window=W()): photo(OUT + "/" + n + ".png")
    return f
ATTENDS = "ATTENDS"                                       # une étape qui rend ce mot est rejouée au pas suivant
def quand(cond, n=1, max=400):
    """Attendre que cond soit vraie n pas de suite, au lieu d'un nombre de pas deviné ; au bout de max pas, on passe : le contrôle suivant dira ce qui manque"""
    k = [0, 0, 0]
    def f():
        k[0] += 1; k[1] = k[1] + 1 if cond() else 0; k[2] = k[2] or time.time()
        if k[1] < n and k[0] >= max: print("DIAG attente abandonnée après", k[0], "pas et", round(time.time() - k[2]), "s", flush=True)
        return None if k[1] >= n or k[0] >= max else ATTENDS
    return f
def esc(): touche("ESC")
def devant():
    """Windows : la pipette lit la fenêtre qui est sous la souris. Le terminal qui lance l'essai ne doit pas couvrir Blender"""
    if sys.platform != "win32": return
    import ctypes
    u = ctypes.windll.user32; V = ctypes.c_void_p; P = ctypes.WINFUNCTYPE(ctypes.c_bool, V, V); n = [0]
    def une(h, _):                                      # les siennes seulement : deux essais tournent à la fois, monter la fenêtre de l'autre couvrirait celle-ci
        d = ctypes.c_ulong(); u.GetWindowThreadProcessId(V(h), ctypes.byref(d)); c = ctypes.create_unicode_buffer(64); u.GetClassNameW(V(h), c, 64)
        if d.value == os.getpid() and c.value == "GHOST_WindowClass": n[0] += bool(u.SetWindowPos(V(h), V(-1), 0, 0, 0, 0, 0x13))      # au premier plan, sans bouger ni prendre le clavier
        return True
    u.EnumWindows(P(une), None); print("DEVANT", n[0], flush=True)
def lance(L, pas=.35):
    pas *= LENT
    def run():
        if not prete(): return .15
        if not L: print("FIN"); sys.stdout.flush(); os._exit(0)
        f = L.pop(0)
        try:
            if f() == ATTENDS: L.insert(0, f)
        except Exception: print("ECHEC", getattr(f, "__name__", f)); traceback.print_exc()
        return pas
    bpy.app.timers.register(run, first_interval=2.2, persistent=True)


# ---------------------------------------------------------------- vrais glissés, étalés sur plusieurs pas
rien = lambda: None
def dessous(k, r="UI"):
    """La commande du bouton qui est sous la souris, telle que Blender la donne ; vide s'il n'y en a pas"""
    wm = bpy.context.window_manager; wm.clipboard = ""
    for a in W().screen.areas:
        for q in a.regions if a.type == k else ():
            if q.type != r or wm.clipboard: continue
            try:
                with bpy.context.temp_override(window=W(), area=a, region=q): bpy.ops.ui.copy_python_command_button()
            except RuntimeError: pass
    return wm.clipboard
def amene(ou, max=60):
    """Le bouton est sous le bord de son volet (fenêtre basse) : la molette, comme à la main, jusqu'à ce qu'il se voie. ou() donne (région, x, y)"""
    k = [0]
    def f():
        r, x, y = ou(); k[0] += 1
        if r.y + 12 <= y <= r.y + r.height - 12 or k[0] > max: return None
        c = r.x + r.width // 2, r.y + r.height // 2; ev(*c); ev(*c, "WHEELDOWNMOUSE" if y < r.y + 12 else "WHEELUPMOUSE", "PRESS"); return ATTENDS
    return f
def vue():
    """Un contexte dans la compo, même détachée dans sa fenêtre"""
    w, a = next((w, a) for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == "VIEW_3D")
    return bpy.context.temp_override(window=w, area=a, region=next(r for r in a.regions if r.type == "WINDOW"))
def geste(calc): return ("G", calc)
def presse(x, y):
    """Un vrai clic sur un bouton : la souris arrive, s'arrête, appuie, relâche. Un bouton tout juste dessiné ne prend pas un clic du même instant"""
    return [lambda: ev(x + 2, y), lambda: ev(x, y), lambda: ev(x, y, "LEFTMOUSE", "PRESS"), lambda: ev(x, y, "LEFTMOUSE", "RELEASE")]
def tire(x0, y0, dx, dy=0, fin=True, **m):
    P = [lambda: (ev(x0 - 40, y0), ev(x0 - 3, y0), ev(x0, y0, **m)), lambda: ev(x0, y0, "LEFTMOUSE", "PRESS", **m), *[(lambda q=q: ev(x0 + dx * q / 4, y0 + dy * q / 4, **m)) for q in range(1, 5)]]
    return P + ([lambda: ev(x0 + dx, y0 + dy, "LEFTMOUSE", "RELEASE", **m), rien] if fin else [rien])
LENT = float(os.environ.get("LENT", 1))                    # LENT=2 : Mac chargé, les gestes simulés ont besoin de plus de temps
def deroule(Q, pas=.1):
    pas *= LENT
    out = []
    def run():
        if not prete(): return .15
        f = out.pop(0) if out else Q.pop(0) if Q else None
        if f is None: print("FIN"); sys.stdout.flush(); os._exit(0)
        try:
            if isinstance(f, tuple): out[:0] = f[1]()
            elif f() == ATTENDS: out.insert(0, f)
        except Exception: print("ECHEC"); traceback.print_exc()
        return pas
    bpy.app.timers.register(run, first_interval=2.2, persistent=True)
