"""La liaison directe entre les machines qui travaillent ensemble : des messages, avec ou sans fichier, chiffrés d'un bout à l'autre. Que du calcul, rien de Blender.
Celui qui partage écoute, les autres se connectent à lui ; aucun serveur ne passe entre eux. Le secret de l'invitation (partage_code.py) sert de clé à TLS : sans lui on n'entre pas, et personne sur le chemin ne peut lire ni changer ce qui passe.
Un seul fil d'exécution s'occupe du réseau. Blender, lui, dépose des messages (envoie) et ramasse ceux qui sont arrivés (ramasse), sans jamais attendre.
Un message est un dictionnaire JSON précédé de sa taille. Un gros fichier part en morceaux, entre lesquels les petits messages passent : la souris des autres ne se fige pas pendant un envoi."""
import collections
import json
import os
import re
import selectors
import socket
import ssl
import struct
import threading
import time

CHIFFRES = "ECDHE-PSK-CHACHA20-POLY1305"                # une clé neuve à chaque liaison : un code volé plus tard ne rend pas lisible ce qui est déjà passé
TETE = struct.Struct("!BII")                            # sorte (M message, D morceau), numéro du fichier, taille
MESSAGE, MORCEAU, FICHIER = 8 * 2 ** 20, 2 ** 17, 2 ** 30              # tailles les plus grandes acceptées
PETIT, COURT, PLEIN, RETARD, LENT = 2 ** 19, 2 ** 14, 2 ** 28, 5000, 2 ** 31            # un message de qui n'a pas à envoyer de fichier ; un de ceux qui sont toujours courts ; octets reçus et pas encore lus, avant de faire patienter ; messages, puis octets, qu'un muet laisse s'entasser
MOITIE = re.compile(rb"(?<!\\)(?:\\\\)*\\u[dD][89a-fA-F]")   # une moitié de caractère : aucun texte n'en contient, et elle ne se réécrit pas
ATTENTE, PRESSE, SILENCE, BAT = 8.0, 1.5, 45.0, 10.0    # secondes : pour se saluer, quand d'autres attendent leur tour, avant de croire l'autre parti, entre deux signes de vie
COURTS, OBJETS = {"salut", "ici", "media", "redis", "vie"}, 20       # OBJETS : un texte JSON, une fois lu, pèse vingt fois plus en mémoire
BLOQUE = 120.0                                          # secondes sans pouvoir rien lui envoyer : il ne lit plus
INVITES, GARDEES, FILE, PAREILS = 24, 8, 5000, 4        # GARDEES : places que ceux qui ne font que commenter ne prennent pas ; FILE : messages d'une même personne qui attendent d'être lus, avant de la faire patienter ; PAREILS : visiteurs d'une même adresse en train de se présenter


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


def _oublie():
    """Après une coupure brutale, Python laisse l'erreur dans la file d'OpenSSL, et la liaison suivante, en bon état, croit qu'elle est pour elle. Demander un chiffre qui n'existe pas vide cette file"""
    try:
        ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).set_ciphers("AUCUN")
    except ssl.SSLError:
        pass


class Attente:
    """Un fichier qui se prépare à côté : il garde sa place dans la file, et part quand il est prêt. f() → ses octets ; None s'il n'a pas pu être fait"""

    def __init__(self, f):
        self.b, self.pret = None, False

        def fait():
            try:
                self.b = f()
            except (OSError, ValueError, MemoryError):
                pass
            self.pret = True
        threading.Thread(target=fait, daemon=True).start()


class Lien:
    """Une liaison ouverte avec une autre machine"""

    def __init__(self, n, s, role, ou=""):
        self.ou, self.marque = ou, s.get_channel_binding("tls-unique") or b""        # marque : ne se connaît qu'aux deux bouts de cette liaison
        self.n, self.s, self.role, self.fichier = n, s, role, 0            # fichier : taille des fichiers qu'on accepte de lui
        self.vite, self.lourd = collections.OrderedDict(), collections.deque()       # les petits messages passent devant
        self.sort, self.entre, self.fichiers, self.nombre, self.poids = memoryview(b""), bytearray(), {}, 0, 0      # nombre, poids : ses messages qui attendent d'être lus
        self.vu, self.dit, self.ferme, self.suivant, self.rang = time.monotonic(), 0.0, False, 1, 0
        self.laisse = False                             # l'hôte l'a laissé entrer. Avant, il ne peut que se présenter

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

    def entasse(self):
        """Octets en mémoire qui attendent de partir vers lui : (ses messages, à lui seul ; les colis, les mêmes pour tous). Le projet du début n'en est pas : il peut être long à recevoir"""
        return sum(map(len, self.vite.values())), sum(len(f) for m, f, _i, _n in self.lourd if isinstance(f, bytes) and m.get("t") != "bienvenue")

    def prochain(self):
        """Ce qui part maintenant, ou None ; une fonction, quand il faut d'abord lire le disque : elle s'appelle sans tenir le verrou"""
        if self.vite:
            return self.vite.popitem(last=False)[1]
        if not self.lourd:
            return None
        q = self.lourd[0]
        m, f, i, n = q
        if isinstance(f, Attente):
            if not f.pret:
                return None
            if f.b is None:
                raise ValueError("fichier trop gros")
            f = q[1] = f.b
        if i < len(f):
            q[2] = i + MORCEAU
            return (lambda: self._morceau(m, f, i, n)) if not isinstance(f, bytes) else self._morceau(m, f, i, n)
        self.lourd.popleft()
        return _paquet(m, n)


    def _morceau(self, m, f, i, n):
        try:
            b = f[i:i + MORCEAU]
        except OSError:                                 # réécrit pendant l'envoi, ou débranché : ce qui est parti est à oublier
            self.lourd[0][:2] = {**m, "rate": True}, b""
            return None
        return TETE.pack(68, n, len(b)) + b


def _paquet(m, n=0):
    b = json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode()
    return TETE.pack(77, n, len(b)) + b


class Fil:
    """Le réseau d'un partage. Côté hôte : ecoute. Côté invité : rejoint. Les événements ramassés : ("entre", n, rôle), ("message", n, dictionnaire, fichier ou None, rôle), ("sort", n, raison), ("rate", 0, raison)"""

    def __init__(self):
        self.verrou, self.recus, self.liens = threading.Lock(), collections.deque(), {}
        self.sel, self.fini, self.port, self.compte = selectors.DefaultSelector(), False, 0, 0
        self.reveil, r = socket.socketpair()
        r.setblocking(False)
        self.sel.register(r, selectors.EVENT_READ, "reveil")
        self.fil, self.poids, self.saluent, self.cles, self.derniers = None, 0, [], None, {}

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
                (a, b), peu = q.entasse(), q.role == "commenter" and self.cles          # peu : on ne lui fait pas confiance, et ils peuvent être seize
                if len(q.lourd) + len(q.vite) > RETARD or a > (PLEIN // 16 if peu else PLEIN) or b > (PLEIN if peu else LENT):
                    q.ferme = True                      # il ne lit plus rien
                q.depose(m, fichier, cle)               # après le compte : un seul gros colis ne fait sortir personne
        self._sonne()

    def laisse(self, n):
        """L'hôte l'accepte : il peut parler"""
        with self.verrou:
            if n in self.liens:
                self.liens[n].laisse = True

    def _dehors(self, ou):
        """Combien, venus de là, ont l'invitation mais ne sont pas encore entrés"""
        with self.verrou:
            return sum(q.ou == ou and not q.laisse for q in self.liens.values())

    def marque(self, n):
        with self.verrou:
            m = self.liens[n].marque if n in self.liens else b""
        if len(m) < 12:                                 # sans elle, le numéro ne prouverait rien
            raise ValueError("pas encore présenté")
        return m

    def adresse(self, n):
        with self.verrou:
            return self.liens[n].ou if n in self.liens else ""

    def projets(self):
        """Combien de personnes sont en train de recevoir le projet : chacune en garde une copie en mémoire"""
        with self.verrou:
            return sum(any(q[0].get("t") == "bienvenue" for q in list(x.lourd)[:3]) for x in self.liens.values())

    def admet(self, n, taille):
        """Les fichiers qu'on accepte de lui, jusqu'à cette taille. Personne n'en envoie avant d'être présenté"""
        with self.verrou:
            if n in self.liens:
                self.liens[n].fichier = min(taille, FICHIER)

    def retard(self, n):
        """Fichiers et gros messages qui attendent de partir vers lui"""
        with self.verrou:
            q = self.liens.get(n)
            return len(q.lourd) + sum(len(b) > PETIT for b in q.vite.values()) if q else 0

    def tous(self, role=None):
        with self.verrou:
            return [n for n, q in self.liens.items() if not q.ferme and role in (None, q.role)]

    def ramasse(self, n=500):
        out = []
        with self.verrou:
            while self.recus and len(out) < n:
                q = self.recus.popleft()
                if q[0] == "message":
                    self.poids -= q[5]
                    if self.derniers.get(q[6]) is q:
                        del self.derniers[q[6]]
                    if q[1] in self.liens:
                        self.liens[q[1]].nombre -= 1
                        self.liens[q[1]].poids -= q[5]
                out.append(tuple(q[:5]))
        return out

    def change_cles(self, cles):
        with self.verrou:
            self.cles = cles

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
        if not self._entre(gagne[0], role):
            self.recus.append(("rate", 0, "personne"))
            return self._range()
        self._tourne()

    def _entre(self, s, role, cle=None, ou=""):
        """cle : celle qu'il a prouvée. L'invitation a pu changer pendant qu'il se présentait"""
        try:
            s.setblocking(False)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:                                 # déjà reparti
            s.close()
            return False
        with self.verrou:
            if cle is not None and cle != self.cles[role]:
                s.close()
                return False
            self.compte += 1
            q = self.liens[self.compte] = Lien(self.compte, s, role, ou)
        self.sel.register(s, selectors.EVENT_READ, q)
        self.recus.append(("entre", q.n, role))
        return True

    def _accueille(self, porte):
        """Quelqu'un frappe : on se salue à part, pour qu'un visiteur muet ne bloque personne"""
        try:
            s, a = porte.accept()
        except OSError:
            return
        a = (":".join(a[0].split(":")[:4]) if a[0].count(":") > 3 else a[0],)       # en IPv6, une même maison a des milliards d'adresses
        if len(self.liens) >= INVITES or not self._place(a[0]):
            s.close()
            return
        q = {"ou": a[0], "vu": time.monotonic(), "s": s}
        self.saluent.append(q)

        def salue():
            vu, avec = [], self.cles
            try:
                s.settimeout(ATTENTE)
                t = q["s"] = contexte(avec, True, vu).wrap_socket(s, server_side=True, do_handshake_on_connect=False)
                t.do_handshake()
                self.salues.append((q, t, vu[-1], avec[vu[-1]]))
            except (OSError, ValueError, IndexError):   # mauvais secret, ou pas un Nemo Kit
                q["s"].close()
                self.salues.append((q, None, None, None))
            self._sonne()
        threading.Thread(target=salue, daemon=True).start()

    def _place(self, ou):
        """Y a-t-il de la place pour saluer quelqu'un de plus, venu de là ? Sinon le plus ancien cède la sienne, s'il a eu le temps de parler : des visiteurs muets ne tiennent pas la porte fermée"""
        siens = [q for q in self.saluent if q["ou"] == ou]
        L = siens if len(siens) >= PAREILS else self.saluent if len(self.saluent) >= INVITES * 2 else None
        if L is None:
            return True
        if time.monotonic() - L[0]["vu"] < PRESSE:
            return False
        q = L[0]
        self.saluent.remove(q)
        try:
            q["s"].shutdown(socket.SHUT_RDWR)           # il est attendu ailleurs, qui le fermera
        except (OSError, ValueError):
            pass
        return True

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
                    attendu = q[0] in self.saluent
                    if attendu:
                        self.saluent.remove(q[0])
                    if q[1] is None:
                        continue
                    if not attendu or len(self.liens) >= INVITES or q[2] == "commenter" and len(self.tous(q[2])) >= INVITES - GARDEES or self._dehors(q[0]["ou"]) >= PAREILS:      # plus de place
                        q[1].close()
                        continue
                    self._entre(q[1], q[2], q[3], q[0]["ou"])
                self._veille()
        finally:
            self._range()

    def _presse(self):
        """TLS garde-t-il des octets déjà déchiffrés, que le système ne signale plus ?"""
        return any(q.s.pending() for q in self.liens.values() if not q.ferme)

    def _pousse(self):
        """Écrit tout ce que chaque liaison veut bien prendre"""
        for q in list(self.liens.values()):
            disque = False
            for _ in range(16):
                if q.ferme or disque and not len(q.sort):       # un morceau de disque à la fois : les autres n'attendent pas un disque lent
                    break
                if not len(q.sort):
                    try:
                        with self.verrou:
                            b = q.prochain()
                        disque = callable(b)
                        b = b() if disque else b
                    except (ValueError, UnicodeError):
                        self._quitte(q, "coupe")
                        break
                    if b is None:
                        if disque:
                            continue
                        break
                    q.sort, q.dit = memoryview(b), time.monotonic()
                try:
                    q.sort = q.sort[q.s.send(q.sort):]
                    q.dit = time.monotonic()
                except (ssl.SSLWantReadError, ssl.SSLWantWriteError):
                    break
                except (OSError, ValueError):
                    self._quitte(q, "coupe")
            if not q.ferme and q.s.fileno() >= 0:
                self.sel.modify(q.s, selectors.EVENT_READ | (selectors.EVENT_WRITE if len(q.sort) or q.vite or q.lourd and not (isinstance(q.lourd[0][1], Attente) and not q.lourd[0][1].pret) else 0), q)

    def _lit(self, q):
        if q.ferme:
            return
        if self._plein(q):                              # Blender est occupé : l'autre patiente
            q.vu = time.monotonic()
            time.sleep(.005)
            return
        try:
            for _ in range(64):
                b = q.s.recv(65536)
                if not b:
                    return self._quitte(q, "parti")
                q.entre += b
                q.vu = time.monotonic()
                self._decoupe(q)
                if self._plein(q):
                    return
        except (ssl.SSLWantReadError, ssl.SSLWantWriteError):
            pass
        except (OSError, ValueError, UnicodeDecodeError, RecursionError):
            self._quitte(q, "coupe")

    def _plein(self, q):
        """Chacun a sa part : un bavard ne fait patienter que lui. Celui qui n'envoie pas de fichier en a une petite"""
        return q.poids > (PLEIN if q.fichier else PLEIN // 16) or q.nombre > FILE

    def _decoupe(self, q):
        while len(q.entre) >= TETE.size:
            sorte, n, t = TETE.unpack_from(q.entre)
            if sorte not in (68, 77) or t > (MORCEAU if sorte == 68 else MESSAGE if q.fichier else PETIT) or sorte == 68 and not q.fichier:
                raise ValueError("message refusé")
            if len(q.entre) < TETE.size + t:
                return
            if self.cles and not q.laisse and (sorte == 68 or t > 1024):
                raise ValueError("pas encore entré")
            b = bytes(memoryview(q.entre)[TETE.size:TETE.size + t])
            del q.entre[:TETE.size + t]
            if sorte == 68:
                f = q.fichiers.setdefault(n, bytearray())
                f += b
                if len(q.fichiers) > 4 or sum(map(len, q.fichiers.values())) > q.fichier:
                    raise ValueError("fichier trop gros")
                continue
            if MOITIE.search(b):
                raise ValueError("message refusé")
            m = json.loads(b)
            if not isinstance(m, dict):
                raise ValueError("message refusé")
            f = q.fichiers.pop(n, None) if n else None
            if m.pop("rate", None):                     # l'autre n'a pas pu lire son fichier jusqu'au bout
                f = n = None
            t = m.get("t")
            if self.cles and not q.laisse and t not in ("salut", "cle", "vie") or t.__class__ is str and t in COURTS and len(b) > COURT:
                raise ValueError("message refusé")
            if t != "vie":
                self._range_message(q, m, f if f is not None else b"" if n else None, len(b) * OBJETS + len(f or b""))

    def _range_message(self, q, m, f, w):
        """Une souris, un geste en cours : seul le dernier compte, il prend la place de celui qui n'est pas encore lu"""
        t = m.get("t")
        k = (q.n, t, None if self.cles else str(m.get("n"))[:12]) if t in ("ici", "vif") else None
        with self.verrou:
            vieux = self.derniers.get(k) if k else None
            if vieux is not None:
                self.poids += w - vieux[5]
                q.poids += w - vieux[5]
                vieux[2], vieux[5] = m, w
                return
            r = ["message", q.n, m, f, q.role, w, k]
            if k:
                self.derniers[k] = r
            self.poids += w
            q.nombre += 1
            q.poids += w
            self.recus.append(r)

    def _veille(self):
        t = time.monotonic()
        for q in list(self.liens.values()):
            if q.ferme:
                self._quitte(q, "renvoye")
            elif t - q.vu > SILENCE:
                self._quitte(q, "silence")
            elif len(q.sort) and t - q.dit > BLOQUE:
                self._quitte(q, "silence")
            elif t - q.dit > BAT and not len(q.sort):
                with self.verrou:
                    q.depose({"t": "vie"}, cle="vie")

    def _quitte(self, q, raison):
        with self.verrou:
            if self.liens.pop(q.n, None) is None:
                return
            q.ferme = True
            if self.cles and sum(r[5] for r in self.recus if r[0] == "message" and r[4] == q.role and r[1] not in self.liens) > (PLEIN if q.fichier else PLEIN // 16):
                self._oublie_messages(q.n)              # revenir sans cesse ne contourne pas sa part
        try:
            self.sel.unregister(q.s)
        except (KeyError, ValueError):
            pass
        q.s.close()
        _oublie()
        self.recus.append(("sort", q.n, raison))

    def _oublie_messages(self, n):
        garde = [r for r in self.recus if r[0] != "message" or r[1] != n]
        self.poids -= sum(r[5] for r in self.recus if r[0] == "message" and r[1] == n)
        self.derniers = {k: r for k, r in self.derniers.items() if r[1] != n}
        self.recus.clear()
        self.recus.extend(garde)

    def _range(self):
        for q in list(self.liens.values()):
            self._quitte(q, "fini")
        for k in list(self.sel.get_map().values()):
            k.fileobj.close()
        self.sel.close()
