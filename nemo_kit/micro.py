"""Écouter le micro choisi dans les réglages du système, sans rien installer : Windows, macOS et Linux ont chacun leur façon, tout le reste est commun.
Le son est gardé en une voie. Rien de Blender ici."""
import ctypes as C
import os
import plistlib
import shutil
import sys
import tempfile
import threading
import time
import wave
from contextlib import contextmanager
import numpy as np

RATE, BLOC = 48000, 2400                                # échantillons par seconde ; par paquet reçu, un vingtième de seconde
ATTEND, MARCHE = "ATTEND", "MARCHE"                     # l'accord du système n'est pas encore donné ; le micro écoute
SANS = "Aucun micro trouvé. En brancher un, puis le choisir dans les réglages de son du système"
REFUS = "Blender n'a pas le droit d'écouter le micro. À permettre dans les réglages de confidentialité du système, rubrique Micro"
GARDES = []


class Muet(Exception):
    """Le micro ne peut pas écouter ; le message dit pourquoi"""


class Prise:
    """Une écoute en cours. Les sortes de prises, une par système, remplissent « lus » ou disent où elles en sont"""

    def __init__(self):
        self.lus, self.n, self.fort, self.t0, self.faute = [], 0, 0.0, None, None

    def etat(self):
        if self.faute:
            raise Muet(self.faute)
        return MARCHE if self.t0 is not None else ATTEND

    def recoit(self, octets):
        """Un paquet arrive. Il arrive toujours un peu tard : le moins en retard de tous dit quand l'écoute a vraiment commencé"""
        x = np.frombuffer(octets, "<i2")
        if not len(x):
            return
        self.lus.append(x)
        self.n += len(x)
        t = time.perf_counter() - self.n / RATE
        self.t0 = t if self.t0 is None else min(self.t0, t)
        self.fort = max(self.fort, float(np.abs(x.astype(np.int32)).max()) / 32768)

    def niveau(self):
        """Le plus fort entendu depuis la dernière question, de 0 à 1"""
        v, self.fort = self.fort, 0.0
        return v

    def place(self, t):
        """L'endroit de la prise, en secondes, qui a été dit à l'instant t de time.perf_counter()"""
        return max(0.0, t - self.t0) if self.t0 is not None else 0.0

    def coupe(self):
        """Arrête l'écoute → les échantillons, de -1 à 1"""
        self.ferme()
        return np.concatenate(self.lus).astype(np.float32) / 32768 if self.lus else np.zeros(0, np.float32)


# ---------------------------------------------------------------- Windows : winmm
class Entete(C.Structure):
    _fields_ = [("data", C.c_void_p), ("long", C.c_uint32), ("recu", C.c_uint32), ("user", C.c_void_p), ("etat", C.c_uint32), ("tours", C.c_uint32), ("suite", C.c_void_p), ("reserve", C.c_void_p)]


class Forme(C.Structure):
    _pack_ = 1
    _fields_ = [("sorte", C.c_uint16), ("voies", C.c_uint16), ("rate", C.c_uint32), ("debit", C.c_uint32), ("pas", C.c_uint16), ("bits", C.c_uint16), ("plus", C.c_uint16)]


class Windows(Prise):
    """Une ronde de paquets que Windows remplit ; on vient voir lesquels sont pleins, il n'appelle jamais Python"""
    TOUR = 60                                           # trois secondes d'avance

    def __init__(self):
        super().__init__()
        self.dll, self.h = C.WinDLL("winmm"), C.c_void_p()
        for n in ("waveInPrepareHeader", "waveInUnprepareHeader", "waveInAddBuffer"):
            getattr(self.dll, n).argtypes = [C.c_void_p, C.c_void_p, C.c_uint]
        for n in ("waveInStart", "waveInReset", "waveInClose"):
            getattr(self.dll, n).argtypes = [C.c_void_p]
        self.dll.waveInOpen.argtypes = [C.c_void_p, C.c_uint, C.c_void_p, C.c_void_p, C.c_void_p, C.c_uint]
        if not self.dll.waveInGetNumDevs():
            raise Muet(SANS)
        f = Forme(1, 1, RATE, RATE * 2, 2, 16, 0)
        e = self.dll.waveInOpen(C.byref(self.h), 0xFFFFFFFF, C.byref(f), None, None, 0)
        if e:                                           # 2 et 6 : pas de micro ; le reste : pris par un autre programme, ou refusé
            raise Muet(SANS if e in (2, 6) else REFUS)
        self.bufs = [C.create_string_buffer(BLOC * 2) for _ in range(self.TOUR)]
        self.tetes = [Entete(C.cast(b, C.c_void_p), BLOC * 2) for b in self.bufs]
        for q in self.tetes:
            self.dll.waveInPrepareHeader(self.h, C.byref(q), C.sizeof(q))
            self.dll.waveInAddBuffer(self.h, C.byref(q), C.sizeof(q))
        self.i, self.fin = 0, threading.Event()
        if self.dll.waveInStart(self.h):
            self.ferme()
            raise Muet(REFUS)
        self.fil = threading.Thread(target=self.suit, daemon=True)
        self.fil.start()

    def prend(self):
        """Le paquet suivant, s'il est rendu. → lui, ou None"""
        q = self.tetes[self.i]
        if not q.etat & 1:
            return None
        self.recoit(self.bufs[self.i].raw[:q.recu])
        q.etat, q.recu = q.etat & ~1, 0
        self.i = (self.i + 1) % self.TOUR
        return q

    def suit(self):
        while not self.fin.wait(.01):
            while q := self.prend():
                self.dll.waveInAddBuffer(self.h, C.byref(q), C.sizeof(q))

    def ferme(self):
        if not self.h:
            return
        self.fin.set()
        if hasattr(self, "fil"):
            self.fil.join(2)
        self.dll.waveInReset(self.h)                    # rend tous les paquets, le dernier à moitié plein, les autres vides
        for _ in range(self.TOUR):
            self.prend()
        for q in self.tetes:
            self.dll.waveInUnprepareHeader(self.h, C.byref(q), C.sizeof(q))
        self.dll.waveInClose(self.h)
        self.h = None


# ---------------------------------------------------------------- Linux : PulseAudio, que PipeWire comprend aussi
class Linux(Prise):
    def __init__(self):
        super().__init__()
        try:
            self.dll = C.CDLL("libpulse-simple.so.0")
        except OSError:
            raise Muet("Il manque libpulse-simple sur ce Linux : l'installer avec le gestionnaire de paquets") from None

        class Sorte(C.Structure):
            _fields_ = [("format", C.c_int), ("rate", C.c_uint32), ("voies", C.c_uint8)]

        class Tampon(C.Structure):
            _fields_ = [(n, C.c_uint32) for n in ("maxi", "but", "avant", "mini", "paquet")]
        self.dll.pa_simple_new.restype = C.c_void_p
        self.dll.pa_simple_new.argtypes = [C.c_char_p, C.c_char_p, C.c_int, C.c_char_p, C.c_char_p, C.c_void_p, C.c_void_p, C.c_void_p, C.c_void_p]
        self.dll.pa_simple_read.argtypes = [C.c_void_p, C.c_void_p, C.c_size_t, C.c_void_p]
        self.dll.pa_simple_free.argtypes = [C.c_void_p]
        e, tout = C.c_int(), 0xFFFFFFFF
        self.s = self.dll.pa_simple_new(None, b"Nemo Kit", 2, None, b"Voix", C.byref(Sorte(3, RATE, 1)), None, C.byref(Tampon(tout, tout, tout, tout, BLOC * 2)), C.byref(e))
        if not self.s:
            raise Muet(SANS)
        self.fin = threading.Event()
        self.fil = threading.Thread(target=self.suit, daemon=True)
        self.fil.start()

    def suit(self):
        b, e = C.create_string_buffer(BLOC * 2), C.c_int()
        while not self.fin.is_set():
            if self.dll.pa_simple_read(self.s, b, len(b), C.byref(e)) < 0:
                self.faute = "Le micro s'est arrêté : débranché, ou coupé par le système"
                break
            self.recoit(b.raw)

    def ferme(self):
        self.fin.set()
        self.fil.join(2)
        if self.s and not self.fil.is_alive():          # un micro qui ne répond plus : on le laisse, plutôt que de lui retirer ce qu'il lit
            self.dll.pa_simple_free(self.s)
        self.s = None


# ---------------------------------------------------------------- macOS : AVAudioRecorder, qui écrit lui-même son fichier
def _declare(programme):
    """Ce programme dit-il à macOS qu'il se sert du micro ? Sans cela, macOS le ferme net à la première écoute"""
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(programme)), "Info.plist"), "rb") as f:
            return "NSMicrophoneUsageDescription" in plistlib.load(f)
    except (OSError, ValueError):
        return False


class Bloc(C.Structure):
    """Ce que macOS rappelle quand on lui a répondu. Il appelle ici une fonction du système qui ne fait rien : la réponse se lit ailleurs"""
    _fields_ = [("isa", C.c_void_p), ("sorte", C.c_int), ("reserve", C.c_int), ("appelle", C.c_void_p), ("fiche", C.c_void_p)]


class Objc:
    """Parler à macOS dans sa langue"""

    def __init__(self):
        self.o = C.CDLL("/usr/lib/libobjc.A.dylib")
        for n in ("Foundation", "AVFoundation"):
            C.CDLL(f"/System/Library/Frameworks/{n}.framework/{n}")
        self.o.objc_getClass.restype = self.o.sel_registerName.restype = C.c_void_p
        self.o.objc_getClass.argtypes = self.o.sel_registerName.argtypes = [C.c_char_p]
        self.o.objc_autoreleasePoolPush.restype, self.o.objc_autoreleasePoolPop.argtypes = C.c_void_p, [C.c_void_p]
        self.envoi = C.cast(self.o.objc_msgSend, C.c_void_p).value

    @contextmanager
    def bassin(self):
        """Ce que macOS prête le temps d'un appel lui est rendu à la fin de cet appel, jamais plus tard"""
        k = self.o.objc_autoreleasePoolPush()
        try:
            yield
        finally:
            self.o.objc_autoreleasePoolPop(k)

    def classe(self, n):
        return self.o.objc_getClass(n.encode())

    def dit(self, x, quoi, *a, rend=C.c_void_p, sortes=()):
        """[x quoi:a…]. sortes : celles des arguments, quand ce ne sont pas des objets"""
        sortes = sortes or (C.c_void_p,) * len(a)
        return C.CFUNCTYPE(rend, C.c_void_p, C.c_void_p, *sortes)(self.envoi)(x, self.o.sel_registerName(quoi.encode()), *a)

    def texte(self, t):
        return self.dit(self.classe("NSString"), "stringWithUTF8String:", t.encode(), sortes=(C.c_char_p,))


class Mac(Prise):
    def __init__(self, programme=""):
        super().__init__()
        if not _declare(programme):
            raise Muet("Ce Blender ne sait pas demander le micro à macOS : prendre celui de blender.org")
        self.q, self.r, self.p = Objc(), None, ""
        with self.q.bassin():
            k = self.droit()
            if k == 3:
                self.lance()
            elif k == 0:
                self.demande()

    def droit(self):
        """0 : pas encore répondu ; 3 : permis. Refusé, par la personne ou par son administrateur : Muet"""
        k = self.q.dit(self.q.classe("AVCaptureDevice"), "authorizationStatusForMediaType:", self.q.texte("soun"), rend=C.c_long)
        if k in (1, 2):
            raise Muet(REFUS)
        return k

    def demande(self):
        """Fait paraître la question de macOS, sans attendre la réponse"""
        c = C.CDLL(None)
        self.fiche = (C.c_ulong * 2)(0, C.sizeof(Bloc))
        self.bloc = Bloc(C.addressof(C.c_void_p.in_dll(c, "_NSConcreteGlobalBlock")), 1 << 28, 0, C.cast(c.getpid, C.c_void_p).value, C.addressof(self.fiche))
        GARDES.append((self.fiche, self.bloc))          # macOS peut répondre bien après la fin de la prise
        self.q.dit(self.q.classe("AVCaptureDevice"), "requestAccessForMediaType:completionHandler:", self.q.texte("soun"), C.addressof(self.bloc), rend=None)

    def lance(self):
        q = self.q
        self.p = os.path.join(tempfile.mkdtemp(prefix="nemo_kit_"), "prise.wav")
        d = q.dit(q.classe("NSMutableDictionary"), "dictionary")
        for k, v in (("AVFormatIDKey", 0x6C70636D), ("AVSampleRateKey", RATE), ("AVNumberOfChannelsKey", 1), ("AVLinearPCMBitDepthKey", 16), ("AVLinearPCMIsFloatKey", 0), ("AVLinearPCMIsBigEndianKey", 0)):
            q.dit(d, "setObject:forKey:", q.dit(q.classe("NSNumber"), "numberWithInt:", v, rend=C.c_void_p, sortes=(C.c_int,)), q.texte(k), rend=None)
        self.r = q.dit(q.dit(q.classe("AVAudioRecorder"), "alloc"), "initWithURL:settings:error:", q.dit(q.classe("NSURL"), "fileURLWithPath:", q.texte(self.p)), d, None)
        if not self.r:
            raise Muet(SANS)
        q.dit(self.r, "setMeteringEnabled:", True, rend=None, sortes=(C.c_bool,))
        if not q.dit(self.r, "record", rend=C.c_bool):
            self.ferme()
            raise Muet(SANS)

    def etat(self):
        with self.q.bassin():
            if self.r is None:
                if self.droit() != 3:
                    return ATTEND
                self.lance()
            s = self.q.dit(self.r, "currentTime", rend=C.c_double)
        if s > 0:
            t = time.perf_counter() - s
            self.t0 = t if self.t0 is None else min(self.t0, t)
        return super().etat()

    def niveau(self):
        if self.r is None:
            return 0.0
        with self.q.bassin():
            self.q.dit(self.r, "updateMeters", rend=None)
            return min(1.0, 10 ** (self.q.dit(self.r, "peakPowerForChannel:", 0, rend=C.c_float, sortes=(C.c_ulong,)) / 20))

    def ferme(self):
        if self.r:
            with self.q.bassin():
                self.q.dit(self.r, "stop", rend=None)
                self.q.dit(self.r, "release", rend=None)
            self.r = None
        if not self.p:
            return
        try:
            with wave.open(self.p, "rb") as w:
                self.lus = [np.frombuffer(w.readframes(w.getnframes()), "<i2")]
        except (OSError, EOFError, wave.Error):
            self.lus = []
        shutil.rmtree(os.path.dirname(self.p), ignore_errors=True)
        self.p = ""


def ecoute(programme=""):
    """Ouvre le micro → la prise en cours. Muet s'il n'y en a pas, ou si le système refuse. programme : celui qui écoute, que macOS doit connaître"""
    return Mac(programme) if sys.platform == "darwin" else Windows() if sys.platform == "win32" else Linux()


def ecrit(p, x, rate=RATE):
    """Le son, d'une ou de plusieurs voies, dans un fichier WAV que tout lit"""
    x = x.reshape(len(x), -1)
    with wave.open(p, "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(rate)
        for i in range(0, len(x), RATE * 60):
            w.writeframes((np.clip(x[i:i + RATE * 60], -1, 1) * 32767).round().astype("<i2").tobytes())
