"""La touche au-dessus de Tab et le double-clic, par de vrais événements du Mac : les gestes simulés de Blender ne connaissent ni l'un ni l'autre. Ils sont remis à la seule fenêtre de l'essai, la souris de l'utilisateur ne bouge pas"""
VRAIS_GESTES = True                                     # lu par un.sh : sans --enable-event-simulate, qui rendrait Blender sourd
import sys, os, ctypes as C; sys.path.insert(0, os.path.dirname(__file__))
if sys.platform != "darwin": print("RESULTAT ok  Mac seulement\nFIN", flush=True); os._exit(0)
from disposer import *
class Pt(C.Structure): _fields_ = [("x", C.c_double), ("y", C.c_double)]
def ns(t): return C.c_void_p(OS_._send(OS_._class("NSString"), "stringWithUTF8String:", None, C.c_char_p(t.encode())))
def nat():
    """La fenêtre de l'essai, réveillée : Blender n'écoute que la fenêtre active, et relit alors la place de la vraie souris ; on lui rend la nôtre aussitôt"""
    n = next(n for n in OS_._cocoa_windows() if "Blender" in OS_._title(n)); OS_._send(OS_._send(n, "delegate"), "windowDidBecomeKey:", None, C.c_void_p(0)); souris(n, 5); return n
def num(n): return C.c_long(OS_._send(n, "windowNumber", C.c_long))
OU = [(900, 500)]
def souris(n, t):
    """1 appui, 2 relâché, 5 bougé, 6 tiré"""
    e = OS_._send(OS_._class("NSEvent"), "mouseEventWithType:location:modifierFlags:timestamp:windowNumber:context:eventNumber:clickCount:pressure:", None, C.c_ulong(t), Pt(*OU[0]), C.c_ulong(0), C.c_double(0), num(n), C.c_void_p(0), C.c_long(0), C.c_long(1), C.c_float(1))
    OS_._send(OS_._send(n, "firstResponder"), {1: "mouseDown:", 2: "mouseUp:", 5: "mouseMoved:", 6: "mouseDragged:"}[t], None, C.c_void_p(e))
def tape(code, car):
    def f():
        n = nat()
        for t in (10, 11): OS_._send(n, "sendEvent:", None, C.c_void_p(OS_._send(OS_._class("NSEvent"), "keyEventWithType:location:modifierFlags:timestamp:windowNumber:context:characters:charactersIgnoringModifiers:isARepeat:keyCode:", None, C.c_ulong(t), Pt(0, 0), C.c_ulong(0), C.c_double(0), num(n), C.c_void_p(0), ns(car), ns(car), C.c_bool(False), C.c_ushort(code))))
    return f
def bouge(ou): return lambda: (OU.__setitem__(0, ou()), nat())
def clique(ou): return lambda: [souris(n, t) for n in [nat()] for t in (1, 2)]
def autre(k):
    """La fenêtre du Mac qui porte cette fenêtre détachée"""
    return OS_.native(F.floating(k), F.titre(F.floating(k)))
def pousse():
    """Blender ne distribue ses événements que s'il en a tiré un de la file du Mac : en mettre un, vide, dans la sienne"""
    e = OS_._send(OS_._class("NSEvent"), "otherEventWithType:location:modifierFlags:timestamp:windowNumber:context:subtype:data1:data2:", None, C.c_ulong(15), Pt(0, 0), C.c_ulong(0), C.c_double(0), C.c_long(0), C.c_void_p(0), C.c_short(0), C.c_long(0), C.c_long(0))
    OS_._send(OS_._send(OS_._class("NSApplication"), "sharedApplication"), "postEvent:atStart:", None, C.c_void_p(e), C.c_bool(False))
def jusqua(cond, n=80):
    """Attendre que Blender ait lu les événements du Mac : il les prend quand il veut"""
    return geste(lambda: [] if cond() or not n else [rien, jusqua(cond, n - 1)])
def traine(k, vers, photo=None):
    """Un vrai glissé, bouton tenu, de l'en-tête d'une zone jusqu'à un point de l'écran ; le Mac envoie tout à la fenêtre d'où l'on est parti"""
    def f():
        w = F.floating(k); n = autre(k) if w else nat(); w = w or W(); m = W(); a = Zo(k, w); r = next(r for r in a.regions if r.type == "HEADER"); x, y = r.x + 3, r.y + r.height / 2; X, Y = vers(); X, Y = X + m.x - w.x, Y + m.y - w.y
        def va(t, p): return lambda: (OU.__setitem__(0, p), souris(n, t), pousse())
        return [lambda: (OU.__setitem__(0, (x, y)), OS_._send(OS_._send(n, "delegate"), "windowDidBecomeKey:", None, C.c_void_p(0)), souris(n, 5)), rien, rien, va(5, (x, y)), rien, rien, va(1, (x, y)), *[va(6, (x + (X - x) * q / 6, y + (Y - y) * q / 6)) for q in range(1, 7)], rien, va(6, (X, Y)), jusqua(lambda: DG.vise.get("texte")), rien, rien, rien, lambda: R.update(texte=DG.vise.get("texte"), alpha=OS_._send(n, "alphaValue", C.c_double))] + ([shot(photo)] if photo else []) + [va(2, (X, Y)), jusqua(lambda: not DG.vise), rien]
    return geste(f)
def dble(ou): return [bouge(ou), rien, clique(ou), clique(ou), *att, *att]
def plein(): return W().screen.show_fullscreen
def seule(): return [a.type for a in W().screen.areas]
def tete(k): r = next(r for r in Zo(k).regions if r.type == "HEADER"); return r
def note(): R["b"] = boites()
def pli(k): return next((q[6] for q in peek.panels(reg("R")) if D.name(q[0]) == k), None)
Q = [calme(), fais("layout", do="RESET"), calme(), montre("Propriétés"), *att, *att, note]
for code, car, nom in ((0x0A, "@", "@, clavier français du Mac"), (0x0A, "²", "², clavier français de PC"), (0x32, "`", "`, clavier américain")):
    Q += [bouge(lambda: dans("TIME", .5, .5)), rien, tape(code, car), *att, *att, v(f"touche au-dessus de Tab ({nom}) : la timeline remplit la fenêtre", lambda: (plein() and seule() == ["DOPESHEET_EDITOR"], seule())), tape(code, car), *att, *att, v("encore : tout comme avant", lambda: (not plein() and boites() == R["b"], boites()))]
Q += [tape(0x00, "q"), *att, v("une autre touche : rien", lambda: (not plein(),)),
      *dble(lambda: onglet("R", "Outils")), v("double-clic sur un onglet : agrandi, onglet devant", lambda: (plein() and larges() and next(r for r in W().screen.areas[0].regions if r.type == "UI").active_panel_category == "Outils", seule())), shot("onglet"), *dble(lambda: (W().screen.areas[0].width - 9, 1040)), v("double-clic encore : revenu", lambda: (not plein() and boites() == R["b"], boites())),
      *dble(lambda: (tete("VIEW").x + 420, tete("VIEW").y + 12)), v("double-clic dans le vide de l'en-tête de la compo : agrandie", lambda: (plein() and seule() == ["VIEW_3D"], seule())), shot("compo"), bouge(lambda: (900, 500)), rien, tape(0x0A, "@"), *att, *att, v("revenue par la touche", lambda: (not plein() and boites() == R["b"],)),
      montre("Propriétés"), *att, lambda: R.update(p=pli(P + "align")), *dble(lambda: (points(P + "align")[0] - 120, points(P + "align")[1])), *att, *att, v("double-clic sur un titre : agrandi", lambda: (plein() and seule() == ["NLA_EDITOR"], seule())), shot("titre"), bouge(lambda: (900, 500)), rien, tape(0x0A, "@"), *att, *att, *att, v("revenu, et le volet n'est pas replié", lambda: (not plein() and boites() == R["b"] and pli(P + "align") is False and R["p"] is False, (boites() == R["b"], R["p"], pli(P + "align")))), shot("revenu"),
      # d'une fenêtre à l'autre
      calme(), traine("TIME", lambda: (W().width / 2, -70)), calme(), *att, *att, v("la timeline lâchée hors de la fenêtre : dans la sienne", lambda: (F.floating("TIME") is not None and Zo("TIME") is None, (R["texte"], forme(), D._now["fen"]))),
      traine("TIME", lambda: dans("VIEW", .5, .93), photo="traine"), calme(), *att, *att, v("reprise dans sa fenêtre et posée au-dessus de la compo", lambda: (not F.nos() and Zo("TIME").y > Zo("VIEW").y, (R["texte"], R["alpha"], forme()))),
      traine("VIEW", lambda: (W().width / 2, -70)), calme(), *att, *att, v("la compo aussi", lambda: (F.floating("VIEW") is not None, (R["texte"], forme()))), traine("VIEW", lambda: dans("R", .1, .5)), calme(), *att, *att, v("et revient à gauche de Propriétés", lambda: (not F.nos() and Zo("VIEW").x < Zo("R").x, (R["texte"], forme()))), v("sa fenêtre était devenue transparente pendant le geste", lambda: (R["alpha"] < 1, R["alpha"])),
      fais("layout", do="RESET"), calme()]
deroule(Q)
