"""La liaison directe entre les machines qui travaillent ensemble : des messages, avec ou sans fichier, chiffrés d'un bout à l'autre. Que du calcul, rien de Blender.
Celui qui partage écoute, les autres se connectent à lui ; aucun serveur ne passe entre eux. Le secret de l'invitation (partage_code.py) sert de clé à TLS : sans lui on n'entre pas, et personne sur le chemin ne peut lire ni changer ce qui passe.
Un seul fil d'exécution s'occupe du réseau. Blender, lui, dépose des messages (envoie) et ramasse ceux qui sont arrivés (ramasse), sans jamais attendre.
Un message est un dictionnaire JSON précédé de sa taille. Un gros fichier part en morceaux, entre lesquels les petits messages passent : la souris des autres ne se fige pas pendant un envoi."""
import collections
import json
import os
import selectors
import socket
import ssl
import struct
import threading
import time
from . import partage_code

CHIFFRES = "ECDHE-PSK-CHACHA20-POLY1305"                # une clé neuve à chaque liaison : un code volé plus tard ne rend pas lisible ce qui est déjà passé
TETE = struct.Struct("!BII")                            # sorte (M message, D morceau), numéro du fichier, taille
MESSAGE, MORCEAU, FICHIER = 8 * 2 ** 20, 2 ** 17, 2 * 2 ** 30        # tailles les plus grandes acceptées
ATTENTE, SILENCE, BAT = 8.0, 45.0, 10.0                 # secondes : pour se saluer, avant de croire l'autre parti, entre deux signes de vie
INVITES, FILE = 24, 20000


def contexte(cles, serveur, vu=None):
    """TLS, avec le secret pour seule preuve d'identité, des deux côtés. cles : {rôle: clé}"""
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if serveur else ssl.PROTOCOL_TLS_CLIENT)
    c.check_hostname = False
    c.verify_mode = ssl.CERT_NONE                       # pas de certificat : c'est la clé partagée qui prouve, dans les deux sens
    c.minimum_version = c.maximum_version = ssl.TLSVersion.TLSv1_2
    c.set_ciphers(CHIFFRES)
    if serveur:
        def qui(nom):
            if nom in cles:
                vu.append(nom)
                return cles[nom]
            return os.urandom(32)                       # un rôle inconnu échoue comme une mauvaise clé
        c.set_psk_server_callback(qui)
    else:
        role, k = next(iter(cles.items()))
        c.set_psk_client_callback(lambda _indice: (role, k))
    return c


class Lien:
    """Une liaison ouverte avec une autre machine"""

    def __init__(self, n, s, role):
        self.n, self.s, self.role = n, s, role
        self.vite, self.lourd = collections.OrderedDict(), collections.deque()       # les petits messages passent devant
        self.sort, self.entre, self.fichiers = memoryview(b""), bytearray(), {}
        self.vu, self.dit, self.ferme, self.suivant, self.rang = time.monotonic(), 0.0, False, 1, 0

    def depose(self, m, fichier=None, cle=None):
        """cle : un message plus récent de la même clé remplace celui qui n'est pas encore parti (la souris, une valeur qu'on tire)"""
        if fichier is None:
            self.rang += 1
            k = cle or self.rang
            self.vite.pop(k, None)
            self.vite[k] = _paquet(m)
        else:
            self.lourd.append([m, fichier, 0, self.suivant])
            self.suivant += 1

    def prochain(self):
        """Ce qui part maintenant, ou None"""
        if self.vite:
            return self.vite.popitem(last=False)[1]
        if not self.lourd:
            return None
        q = self.lourd[0]
        m, f, i, n = q
        if i < len(f):
            q[2] = i + MORCEAU
            b = f[i:i + MORCEAU]
            return TETE.pack(68, n, len(b)) + b
        self.lourd.popleft()
        return _paquet(m, n)


def _paquet(m, n=0):
    b = json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode()
    return TETE.pack(77, n, len(b)) + b


class Fil:
    """Le réseau d'un partage. Côté hôte : ecoute. Côté invité : rejoint. Les événements ramassés : ("entre", n, rôle), ("message", n, dictionnaire, fichier ou None), ("sort", n, raison), ("rate", 0, raison)"""

    def __init__(self):
        self.verrou, self.recus, self.liens = threading.Lock(), collections.deque(), {}
        self.sel, self.fini, self.port, self.compte = selectors.DefaultSelector(), False, 0, 0
        self.reveil, r = socket.socketpair()
        r.setblocking(False)
        self.sel.register(r, selectors.EVENT_READ, "reveil")
        self.fil = None

    # ------------------------------------------------------------ appelé par Blender
    def ecoute(self, cles, port=0):
        """Ouvre la porte. cles : {rôle: clé} → le port"""
        self.cles, self.portes = cles, []
        for famille, a in ((socket.AF_INET, "0.0.0.0"), (socket.AF_INET6, "::")):
            try:
                s = socket.socket(famille, socket.SOCK_STREAM)
                if famille == socket.AF_INET6:
                    s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
                s.bind((a, self.port or port))
                s.listen(8)
                s.setblocking(False)
            except OSError:
                if famille == socket.AF_INET:
                    raise
                continue
            self.port = s.getsockname()[1]
            self.portes.append(s)
            self.sel.register(s, selectors.EVENT_READ, "porte")
        self._part(self._tourne)
        return self.port

    def rejoint(self, role, cle, adresses):
        """Essaie toutes les adresses à la fois, garde la première qui répond avec le bon secret"""
        self._part(self._cherche, role, cle, adresses)

    def envoie(self, n, m, fichier=None, cle=None):
        with self.verrou:
            q = self.liens.get(n)
            if q is not None and not q.ferme:
                q.depose(m, fichier, cle)
        self._sonne()

    def tous(self):
        with self.verrou:
            return [n for n, q in self.liens.items() if not q.ferme]

    def reste(self, n):
        """Octets de fichiers pas encore partis vers lui"""
        with self.verrou:
            q = self.liens.get(n)
            return sum(len(f) - min(i, len(f)) for _m, f, i, _n in q.lourd) if q else 0

    def ramasse(self):
        out = []
        while self.recus and len(out) < 500:
            out.append(self.recus.popleft())
        return out

    def renvoie(self, n):
        """Met quelqu'un dehors"""
        with self.verrou:
            if n in self.liens:
                self.liens[n].ferme = True
        self._sonne()

    def arrete(self):
        self.fini = True
        self._sonne()
        if self.fil is not None and self.fil is not threading.current_thread():
            self.fil.join(2)

    # ------------------------------------------------------------ dans son propre fil
    def _part(self, f, *a):
        self.fil = threading.Thread(target=f, args=a, name="nemo-kit-partage", daemon=True)
        self.fil.start()

    def _sonne(self):
        try:
            self.reveil.send(b"x")
        except OSError:
            pass

    def _cherche(self, role, cle, adresses):
        gagne, essais, tour = [], [], threading.Lock()

        def essai(a, port):
            s = None
            try:
                s = socket.create_connection((a, port), ATTENTE)
                s = contexte({role: cle}, False).wrap_socket(s)
            except (OSError, ValueError):
                if s is not None:
                    s.close()
                return
            with tour:
                if gagne or self.fini:
                    s.close()
                else:
                    gagne.append(s)
        for a in adresses:
            essais.append(threading.Thread(target=essai, args=a, daemon=True))
            essais[-1].start()
        fin = time.monotonic() + ATTENTE * 2
        while not gagne and not self.fini and time.monotonic() < fin and any(t.is_alive() for t in essais):
            time.sleep(.05)
        with tour:
            if not gagne:
                gagne.append(None)
        if gagne[0] is None or self.fini:
            if not self.fini:
                self.recus.append(("rate", 0, "personne"))
            return self._range()
        self._entre(gagne[0], role)
        self._tourne()

    def _entre(self, s, role):
        s.setblocking(False)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        with self.verrou:
            self.compte += 1
            q = self.liens[self.compte] = Lien(self.compte, s, role)
        self.sel.register(s, selectors.EVENT_READ, q)
        self.recus.append(("entre", q.n, role))

    def _accueille(self, porte):
        """Quelqu'un frappe : on se salue à part, pour qu'un visiteur muet ne bloque personne"""
        try:
            s, _a = porte.accept()
        except OSError:
            return
        if len(self.liens) + self.attendus >= INVITES:
            s.close()
            return
        self.attendus += 1

        def salue():
            vu = []
            try:
                s.settimeout(ATTENTE)
                t = contexte(self.cles, True, vu).wrap_socket(s, server_side=True)
                self.salues.append((t, vu[-1]))
            except (OSError, ValueError, IndexError):   # mauvais secret, ou pas un Nemo Kit
                s.close()
                self.salues.append(None)
            self._sonne()
        threading.Thread(target=salue, daemon=True).start()

    attendus = 0

    def _tourne(self):
        self.salues = collections.deque()
        try:
            while not self.fini:
                self._pousse()
                for k, quoi in self.sel.select(.5 if not self._presse() else .01):
                    if k.data == "reveil":
                        k.fileobj.recv(4096)
                    elif k.data == "porte":
                        self._accueille(k.fileobj)
                    else:
                        self._lit(k.data)
                while self.salues:
                    q = self.salues.popleft()
                    self.attendus -= 1
                    if q:
                        self._entre(*q)
                self._veille()
        finally:
            self._range()

    def _presse(self):
        """TLS garde-t-il des octets déjà déchiffrés, que le système ne signale plus ?"""
        return any(q.s.pending() for q in self.liens.values() if not q.ferme)

    def _pousse(self):
        """Écrit tout ce que chaque liaison veut bien prendre"""
        for q in list(self.liens.values()):
            for _ in range(16):
                if q.ferme:
                    break
                if not len(q.sort):
                    with self.verrou:
                        b = q.prochain()
                    if b is None:
                        break
                    q.sort, q.dit = memoryview(b), time.monotonic()
                try:
                    q.sort = q.sort[q.s.send(q.sort):]
                except (ssl.SSLWantReadError, ssl.SSLWantWriteError):
                    break
                except (OSError, ValueError):
                    self._quitte(q, "coupe")
            if not q.ferme and q.s.fileno() >= 0:
                self.sel.modify(q.s, selectors.EVENT_READ | (selectors.EVENT_WRITE if len(q.sort) or q.vite or q.lourd else 0), q)

    def _lit(self, q):
        if q.ferme:
            return
        try:
            for _ in range(64):
                b = q.s.recv(65536)
                if not b:
                    return self._quitte(q, "parti")
                q.entre += b
                q.vu = time.monotonic()
                self._decoupe(q)
        except (ssl.SSLWantReadError, ssl.SSLWantWriteError):
            pass
        except (OSError, ValueError, UnicodeDecodeError, RecursionError):
            self._quitte(q, "coupe")

    def _decoupe(self, q):
        while len(q.entre) >= TETE.size:
            sorte, n, t = TETE.unpack_from(q.entre)
            if sorte not in (68, 77) or t > (MORCEAU if sorte == 68 else MESSAGE):
                raise ValueError("message refusé")
            if len(q.entre) < TETE.size + t:
                return
            b = bytes(memoryview(q.entre)[TETE.size:TETE.size + t])
            del q.entre[:TETE.size + t]
            if sorte == 68:
                f = q.fichiers.setdefault(n, bytearray())
                f += b
                if len(q.fichiers) > 4 or sum(map(len, q.fichiers.values())) > FICHIER:
                    raise ValueError("fichier trop gros")
                continue
            m = json.loads(b)
            if not isinstance(m, dict):
                raise ValueError("message refusé")
            f = q.fichiers.pop(n, None) if n else None
            if m.get("t") != "vie":
                if len(self.recus) > FILE:
                    raise ValueError("trop de messages")
                self.recus.append(("message", q.n, m, bytes(f) if f is not None else b"" if n else None))

    def _veille(self):
        t = time.monotonic()
        for q in list(self.liens.values()):
            if q.ferme:
                self._quitte(q, "renvoye")
            elif t - q.vu > SILENCE:
                self._quitte(q, "silence")
            elif t - q.dit > BAT:
                with self.verrou:
                    q.depose({"t": "vie"})

    def _quitte(self, q, raison):
        with self.verrou:
            if self.liens.pop(q.n, None) is None:
                return
            q.ferme = True
        try:
            self.sel.unregister(q.s)
        except (KeyError, ValueError):
            pass
        q.s.close()
        self.recus.append(("sort", q.n, raison))

    def _range(self):
        for q in list(self.liens.values()):
            self._quitte(q, "fini")
        for k in list(self.sel.get_map().values()):
            k.fileobj.close()
        self.sel.close()


def cles(secret_):
    return {r: partage_code.cle(secret_, r) for r in partage_code.ROLES}
