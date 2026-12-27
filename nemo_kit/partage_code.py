"""L'invitation à travailler à plusieurs : un code à copier, qui dit où joindre la machine et porte le secret qui ouvre et chiffre la liaison. Que du calcul, rien de Blender.
Le code vaut une clé : qui l'a peut entrer. Il y en a deux, un pour modifier et un pour commenter, chacun avec son propre secret. Ils ne servent que tant que le partage est ouvert ; un nouveau partage en fait d'autres."""
import base64
import hashlib
import hmac
import ipaddress
import re
import secrets
import socket

TETE = "NEMO"
VERSION = 1
ROLES = ("modifier", "commenter")                       # le rang d'un rôle est écrit dans le code
SECRET, ADRESSES = 20, 8


class Illisible(ValueError):
    pass


def secret():
    return secrets.token_bytes(SECRET)


def cle(s, role):
    """La clé de la liaison. s : le secret de ce rôle, jamais celui de l'autre : le code le porte, et qui l'a peut en tirer toutes les clés"""
    return hmac.new(s, b"nemo-kit partage " + role.encode(), hashlib.sha256).digest()


def gage(a):
    """S'engager sur un tirage sans le montrer"""
    return hashlib.sha256(b"nemo-kit gage " + a).hexdigest()


def numero(marque, a, b):
    """Quatre chiffres, les mêmes des deux côtés d'une liaison. marque : l'empreinte de cette liaison, que TLS ne donne qu'à ses deux bouts ; a, b : le tirage de l'invité et celui de l'hôte"""
    return f"{int(hashlib.sha256(b'nemo-kit numero ' + bytes([len(marque)]) + marque + a + b).hexdigest(), 16) % 10000:04d}"


def preuve(passe, marque):
    """Qu'on a le laissez-passer, sans le montrer ; ne sert que sur cette liaison"""
    return hmac.new(passe, b"nemo-kit retour " + marque, hashlib.sha256).hexdigest()


def ecrit(role, s, adresses):
    """Le code d'une invitation. adresses : [(adresse, port)]"""
    b = bytearray([VERSION, ROLES.index(role)]) + s
    for a, port in adresses[:ADRESSES]:
        ip = ipaddress.ip_address(a.partition("%")[0])
        b += bytes([ip.version]) + ip.packed + port.to_bytes(2, "big")
    b += hashlib.sha256(bytes(b)).digest()[:3]          # une lettre oubliée en copiant se voit tout de suite
    return TETE + "-" + base64.urlsafe_b64encode(bytes(b)).decode().rstrip("=")


def lit(code):
    """(rôle, secret, [(adresse, port)]) d'une invitation. Lève Illisible"""
    t = re.sub(r"\s+", "", code or "")[:600]
    m = re.search(TETE + r"-([A-Za-z0-9_-]+)", t)
    try:
        b = base64.urlsafe_b64decode(m[1] + "=" * (-len(m[1]) % 4))
        corps, fin = b[:-3], b[-3:]
        if hashlib.sha256(corps).digest()[:3] != fin or corps[0] != VERSION:
            raise Illisible("code incomplet")
        role, s, L, i = ROLES[corps[1]], corps[2:2 + SECRET], [], 2 + SECRET
        while i < len(corps):
            if len(L) == ADRESSES:
                raise Illisible("code incomplet")
            n = {4: 4, 6: 16}[corps[i]]
            q = corps[i + 1:i + 3 + n]
            if len(q) != n + 2:
                raise Illisible("code incomplet")
            L.append((str(ipaddress.ip_address(q[:n])), int.from_bytes(q[n:], "big")))
            i += 3 + n
    except (TypeError, KeyError, IndexError, ValueError) as e:
        raise Illisible("Ce code est incomplet ou mal copié") from e
    return role, s, L


def ici():
    """Les adresses de cette machine : celles du réseau de la maison ou du bureau, et celle d'Internet en IPv6 si elle en a une"""
    L = []
    for famille, but in ((socket.AF_INET, "192.0.2.1"), (socket.AF_INET6, "2001:db8::1")):      # adresses d'exemple : rien n'est envoyé, le système dit seulement par où il passerait
        try:
            with socket.socket(famille, socket.SOCK_DGRAM) as s:
                s.connect((but, 9))
                L.append(s.getsockname()[0])
        except OSError:
            pass
    try:
        L += [q[4][0] for q in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass
    out = []
    for a in L:
        ip = ipaddress.ip_address(a.partition("%")[0])
        if not (ip.is_loopback or ip.is_unspecified or ip.is_link_local) and str(ip) not in out:
            out.append(str(ip))
    return out
