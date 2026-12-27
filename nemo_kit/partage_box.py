"""Demander à la box Internet d'ouvrir un passage vers cette machine, le temps d'un partage. Que du calcul, rien de Blender.
Les deux langages des box : UPnP, le plus courant, puis NAT-PMP. Rien ne sort de la maison : on ne parle qu'à la box. Le passage se referme à la fin du partage, et de lui-même après une heure sans nouvelles.
Une box peut refuser, ou l'opérateur partager une adresse entre plusieurs clients : ouvre rend alors None, et seules les machines du même réseau pourront entrer."""
import ipaddress
import json
import os
import re
import socket
import struct
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

GROUPE, DUREE, NOM = ("239.255.255.250", 1900), 3600, "Nemo Kit"
SERVICES = ("WANIPConnection:2", "WANIPConnection:1", "WANPPPConnection:1")
MAX = 300_000


def publique(a):
    """Une adresse qu'on peut joindre depuis Internet"""
    try:
        return ipaddress.ip_address(a).is_global
    except ValueError:
        return False


def _prive(url, chez=None):
    """La box est dans la maison : une réponse qui envoie ailleurs n'est pas suivie"""
    u = urllib.parse.urlsplit(url)
    try:
        a = ipaddress.ip_address(u.hostname or "")
        return u.scheme == "http" and a.is_private and not a.is_loopback and (chez is None or u.hostname == chez)
    except ValueError:
        return False


class _Reste(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_a, **_k):
        return None


_web = urllib.request.build_opener(urllib.request.ProxyHandler({}), _Reste)


# ---------------------------------------------------------------- UPnP
def _cherche(attente):
    """Les adresses des fiches que donnent les box du réseau"""
    out = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(attente)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        for v in (1, 2):
            s.sendto(("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\nST: urn:schemas-upnp-org:device:InternetGatewayDevice:%d\r\n\r\n" % v).encode(), GROUPE)
        try:
            while len(out) < 8:
                b, a = s.recvfrom(4096)
                m = re.search(rb"(?im)^location:\s*(\S+)", b)
                u = m[1].decode("ascii", "ignore") if m else ""
                if _prive(u, a[0]) and u not in out:
                    out.append(u)
        except TimeoutError:
            pass
    return out


def _services(url, texte):
    """[(adresse de commande, service)] que propose cette fiche"""
    base = (re.search(r"<URLBase>\s*(\S+?)\s*</URLBase>", texte) or ("", url))[1]
    out = []
    for q in re.findall(r"<service>(.*?)</service>", texte, re.S):
        t, c = re.search(r"<serviceType>\s*(\S+?)\s*</serviceType>", q), re.search(r"<controlURL>\s*(\S+?)\s*</controlURL>", q)
        if t and c and t[1].endswith(SERVICES):
            u = urllib.parse.urljoin(base, c[1])
            if _prive(u, urllib.parse.urlsplit(url).hostname):
                out.append((u, t[1]))
    return sorted(out, key=lambda q: SERVICES.index(next(s for s in SERVICES if q[1].endswith(s))))


def _dit(u, service, action, **k):
    corps = "".join(f"<{n}>{v}</{n}>" for n, v in k.items())
    x = f'<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:{action} xmlns:u="{service}">{corps}</u:{action}></s:Body></s:Envelope>'
    r = urllib.request.Request(u, x.encode(), {"Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{service}#{action}"'})
    with _web.open(r, timeout=4) as f:
        return f.read(MAX).decode("utf-8", "replace")


def _ma(u):
    """L'adresse de cette machine, vue de cette box"""
    q = urllib.parse.urlsplit(u)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect((q.hostname, q.port or 80))
        return s.getsockname()[0]


def _upnp(port, attente):
    for url in _cherche(attente):
        try:
            with _web.open(url, timeout=4) as f:
                L = _services(url, f.read(MAX).decode("utf-8", "replace"))
        except (OSError, ValueError):
            continue
        for u, service in L:
            try:
                a = re.search(r"<NewExternalIPAddress>\s*([\d.]+)", _dit(u, service, "GetExternalIPAddress"))
                if not a or not publique(a[1]):
                    continue
                for duree in (DUREE, 0):                # certaines box ne savent ouvrir que sans limite de durée
                    try:
                        _dit(u, service, "AddPortMapping", NewRemoteHost="", NewExternalPort=port, NewProtocol="TCP", NewInternalPort=port, NewInternalClient=_ma(u), NewEnabled=1, NewPortMappingDescription=NOM, NewLeaseDuration=duree)
                        return {"genre": "upnp", "url": u, "service": service, "adresse": a[1], "port": port}
                    except urllib.error.HTTPError:
                        continue
            except (OSError, ValueError):
                continue
    return None


# ---------------------------------------------------------------- NAT-PMP
def _passerelle():
    """L'adresse de la box, lue dans les routes du système"""
    try:
        if sys.platform.startswith("linux"):
            with open("/proc/net/route", encoding="ascii") as f:
                for q in map(str.split, f):
                    if q[1] == "00000000":
                        return socket.inet_ntoa(struct.pack("<L", int(q[2], 16)))
        elif sys.platform == "darwin":
            t = subprocess.run(["/sbin/route", "-n", "get", "default"], capture_output=True, text=True, timeout=3).stdout
            m = re.search(r"gateway:\s*([\d.]+)", t)
            return m[1] if m else None
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        pass
    return None


def _pmp_dit(box, b, n, attente, porte=5351):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(attente)
        s.connect((box, porte))
        s.send(b)
        r = s.recv(64)
    if len(r) < n or r[1] != 128 + b[1] or r[2:4] != b"\0\0":
        raise OSError("refusé")
    return r


def _pmp(port, attente, porte=5351):
    box = _passerelle()
    if not box:
        return None
    try:
        a = socket.inet_ntoa(_pmp_dit(box, b"\0\0", 12, attente, porte)[8:12])
        r = _pmp_dit(box, struct.pack("!BBHHHI", 0, 2, 0, port, port, DUREE), 16, attente, porte)
    except OSError:
        return None
    return {"genre": "pmp", "box": box, "adresse": a, "port": struct.unpack("!H", r[10:12])[0], "dedans": port} if publique(a) else None


# ---------------------------------------------------------------- ce dont on se sert
def ouvre(port, attente=2.5):
    """Ouvre un passage vers ce port → ce qu'il faut garder pour le refermer, avec « adresse » et « port » vus d'Internet ; None si la box ne veut pas. Peut prendre quelques secondes : à appeler hors de Blender"""
    for f in (_upnp, _pmp):
        try:
            q = f(port, attente)
        except OSError:                                 # pas de réseau, pas de diffusion possible
            q = None
        if q:
            return q
    return None


def note(chemin, q):
    """Garde sur le disque de quoi refermer un passage, si Blender s'arrête d'un coup"""
    try:
        if q:
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(q, f)
        elif os.path.exists(chemin):
            os.remove(chemin)
    except OSError:
        pass


def reste(chemin):
    """Referme un passage laissé ouvert la fois d'avant"""
    try:
        with open(chemin, encoding="utf-8") as f:
            q = json.load(f)
        with socket.socket() as s:
            s.settimeout(.5)
            if s.connect_ex(("127.0.0.1", int(q.get("dedans", q["port"])))) == 0:
                return                                  # un autre Blender s'en sert encore
        if ferme(q):
            note(chemin, None)
    except (OSError, ValueError, KeyError, TypeError):
        pass


def ferme(q):
    try:
        if q["genre"] == "upnp":
            _dit(q["url"], q["service"], "DeletePortMapping", NewRemoteHost="", NewExternalPort=q["port"], NewProtocol="TCP")
        else:
            _pmp_dit(q["box"], struct.pack("!BBHHHI", 0, 2, 0, q["dedans"], 0, 0), 16, 1)
        return True
    except (OSError, ValueError):
        return False
