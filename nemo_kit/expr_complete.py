"""Ce qu'on propose pendant qu'on écrit une expression : le langage d'After, le JavaScript, les calques, les effets et leurs réglages. Rien de Blender ici.
Un nom suivi de « ( » est une fonction : le curseur se pose entre ses parenthèses."""
import re
from . import text_field
from .text_field import KEYWORDS, tokens

L = str.split
TIME = L("valueAtTime( velocityAtTime( speedAtTime( numKeys key( nearestKey( wiggle( temporalWiggle( smooth( loopOut( loopIn( loopOutDuration( loopInDuration(")
TR = L("position scale rotation opacity xPosition yPosition zPosition xRotation yRotation zRotation anchorPoint")
SPACE = L("toComp( fromComp( toWorld( fromWorld( toCompVec( fromCompVec( toWorldVec( fromWorldVec( fromCompToSurface(")
LAYER = L("transform effect( text index name width height inPoint outPoint startTime hasParent parent active enabled hasVideo hasAudio marker source sourceRectAtTime( sourceTime(")
GLOBAL = L("time value thisComp thisLayer thisProperty velocity speed comp( footage( posterizeTime( timeToFrames( framesToTime( timeToTimecode( linear( ease( easeIn( easeOut( clamp( random( gaussRandom( seedRandom( noise( "
           "length( normalize( dot( cross( lookAt( degreesToRadians( radiansToDegrees( add( sub( mul( div( hexToRgb( rgbToHsl( hslToRgb( Math Object Array Number String Set Map JSON parseInt( parseFloat( isNaN( Infinity") + TIME + TR + LAYER + SPACE
ARRAY = L("length map( filter( reduce( forEach( find( findIndex( findLast( some( every( includes( indexOf( slice( concat( join( flat( flatMap( fill( sort( reverse( toSorted( toReversed( toSpliced( with( at( push( pop( entries( keys( values(")
STRING = L("length split( replace( replaceAll( padStart( padEnd( toUpperCase( toLowerCase( trim( includes( startsWith( endsWith( indexOf( slice( substring( charAt( charCodeAt( at( repeat( match( matchAll(")
MEMBERS = {
    "footage": L("sourceData sourceText dataValue( name"),
    "comp": L("layer( name width height duration frameDuration numLayers marker activeCamera pixelAspect displayStartTime bgColor"),
    "layer": LAYER + TR + SPACE, "transform": TR, "text": ["sourceText"], "prop": ["value", "velocity", "speed", "name"] + TIME, "key": L("time value index"),
    "marks": L("key( nearestKey( numKeys"), "mark": L("time comment duration index name"), "rect": L("left top width height"), "source": L("width height name"), "array": ARRAY, "string": STRING, "number": ["toFixed(", "toString("],
    "Math": L("abs( min( max( round( floor( ceil( trunc( sign( sqrt( cbrt( pow( hypot( sin( cos( tan( asin( acos( atan( atan2( exp( log( log2( log10( random( PI E"),
    "Object": L("keys( values( entries( fromEntries( groupBy( assign("), "Array": L("from( of( isArray("), "Number": L("isFinite( isInteger( parseFloat( MAX_VALUE EPSILON"), "Map": ["groupBy("], "JSON": L("parse( stringify("), "String": ["raw"],
}
KINDS = {"footage": "footage", "sourceData": "array", "comp": "comp", "thisComp": "comp", "layer": "layer", "thisLayer": "layer", "parent": "layer", "activeCamera": "layer", "transform": "transform", "text": "text", "marker": "marks", "sourceRectAtTime": "rect", "source": "source",
         "thisProperty": "prop", "sourceText": "prop string", "key": "key", "nearestKey": "key", "name": "string", **{q: "prop array" for q in TR}, **{q: q for q in ("Math", "Object", "Array", "Number", "Map", "JSON", "String")},
         **{q: "array" for q in L("map filter slice concat toSorted toReversed toSpliced with sort reverse flat flatMap split keys values entries value valueAtTime velocity velocityAtTime toComp fromComp toWorld fromWorld")},
         **{q: "string" for q in L("replace replaceAll padStart padEnd toUpperCase toLowerCase trim substring charAt repeat join toFixed toString timeToTimecode")}, **{q: "number" for q in L("round floor ceil abs time index random linear ease clamp")}}
LOOPS = ("cycle", "pingpong", "offset", "continue")
FEW = 60


def chain(text, pos):
    """L'expression collée juste avant une place : « thisComp.layer("A").transform »"""
    T, k = [q for q in tokens(text[:pos]) if q[2] != "com"], None
    i, deep, start = len(T) - 1, 0, pos
    while i >= 0:
        a, b, kind = T[i]
        s = text[a:b]
        if deep:
            deep += (s in ")]}") - (s in "([{") if kind == "pun" else 0
            start, k = a, "call"
        elif s in (")", "]"):
            if k in ("word", "call"):
                break
            deep, start = 1, a
        elif kind in ("word", "fun", "str") or kind == "key" and s == "this":
            if k == "word":
                break
            start, k = a, "word"
        elif s in (".", "?") and k == "word":
            start, k = a, "dot"
        else:
            break
        if not deep and k == "call" and i and T[i - 1][2] == "pun" and text[T[i - 1][0]] in ")]":
            k = "dot"                                   # effect("A")("B") : deux appels de suite
        i -= 1
    return text[start:pos]


def kind_of(text, e, deep=0):
    """Ce que vaut une expression : calque, compo, propriété…"""
    e = e.strip().rstrip(";")
    if e[:1] in "\"'`" and e[-1:] == e[:1]:
        return "string"
    if e.startswith("[") and e.endswith("]") and chain(e, len(e)) == e:
        return "array"
    if re.search(r"\beffect\s*\((?:[^()]|\([^()]*\))*\)\s*\((?:[^()]|\([^()]*\))*\)$", e):
        return "prop array"
    m = re.search(r"([A-Za-z_$][\w$]*)\s*(?:\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))?$", e)
    if not m:
        return "prop array string"
    if m[1] in ("key", "nearestKey") and re.search(r"\bmarker\s*\??\.\s*\w+\s*\([^()]*\)$", e):
        return "mark"
    if m[1] in KINDS:
        return KINDS[m[1]]
    if m.start() == 0 and deep < 4:
        v = re.findall(r"(?:^|[;{\n,]|\b(?:const|let|var)\b)\s*%s\s*=(?!=)\s*([^;\n]+)" % re.escape(m[1]), text)
        if v:
            return kind_of(text, v[-1], deep + 1)
    return "prop array string"


def layer_of(text, e, deep=0):
    """Nom du calque dont on parle : None pour celui de l'expression"""
    m = re.findall(r"""\blayer\s*\(\s*(["'`])(.*?)\1\s*\)""", e)
    if m:
        return m[-1][1]
    v = re.match(r"\s*([A-Za-z_$][\w$]*)", e)
    if v and deep < 4:
        q = re.findall(r"\b%s\s*=(?!=)\s*([^;\n]+)" % re.escape(v[1]), text)
        if q and q[-1].strip() != e.strip():
            return layer_of(text, q[-1], deep + 1)
    return None


def effect_of(text, e, deep=0):
    """(calque, nom de l'effet) quand l'expression est un réglage d'effet, ou une variable qui en vient"""
    m = re.search(r"""\beffect\s*\(\s*(["'`]?)([^"'`()]*)\1\s*\)\s*\((?:[^()]|\([^()]*\))*\)(?:\.value)?$""", e.strip().rstrip(";"))
    if m:
        return layer_of(text, e[:m.start()]), m[2]
    v = re.fullmatch(r"\s*([A-Za-z_$][\w$]*)\s*", e)
    q = re.findall(r"(?:^|[;{\n,]|\b(?:const|let|var)\b)\s*%s\s*=(?!=)\s*([^;\n]+)" % re.escape(v[1]), text) if v and deep < 4 else ()
    return effect_of(text, q[-1], deep + 1) if q else None


def suggest(text, pos, names, force=False):
    """(place où commence le mot, [(affiché, à écrire, sorte)]) ; names(sorte, calque, effet) donne les noms du projet"""
    head = text[:pos]
    m = re.search(r"""(\w+)\s*\(\s*(["'`])((?:(?!\2)[^\n])*)$""", head)
    if m and text_field.inside(text, pos) == "str":
        e, before, start = m[1], head[:m.start()], pos - len(m[3])
        link = chain(head, len(before.rstrip()[:-1])) if before.rstrip().endswith(".") else ""
        if e == "layer":
            return start, pick(m[3], [(n, n, "Calque") for n in names("layer")])
        if e == "comp":
            return start, pick(m[3], [(n, n, "Compo") for n in names("comp")])
        if e == "footage":
            return start, pick(m[3], [(n, n, "Données") for n in names("file")])
        if e == "effect":
            return start, pick(m[3], [(n, n, "Effet") for n in names("effect", layer_of(text, link))])
        if e.startswith("loop"):
            return start, pick(m[3], [(n, n, "Boucle") for n in LOOPS])
        return pos, []
    m = re.search(r"""\beffect\s*\(\s*(["'`]?)([^"'`()]*)\1\s*\)\s*\(\s*(["'`])((?:(?!\3)[^\n])*)$""", head)
    if m and text_field.inside(text, pos) == "str":
        before = head[:m.start()].rstrip()
        link = chain(head, len(before) - 1) if before.endswith(".") else ""
        return pos - len(m[4]), pick(m[4], [(n, n, "Réglage") for n in names("param", layer_of(text, link), m[2])])
    if text_field.inside(text, pos):
        return pos, []
    word = re.search(r"[A-Za-z_$][\w$]*$", head)
    word = word[0] if word else ""
    start = pos - len(word)
    before = head[:start].rstrip()
    if before.endswith(".") and not re.search(r"(?:\.\.|(?<![\w$)\]])\d[\d_]*\.)$", before):
        e = chain(head, len(before) - (2 if before.endswith("?.") else 1))
        K, own = kind_of(text, e).split(), effect_of(text, e)
        if own and (q := names("shape", *own)):         # un texte, un tableau, un objet… : ce qu'il y a vraiment dedans
            if q[0] == "object":
                return start, pick(word, [(n, n, "Donnée") for n in q[1:] if re.fullmatch(r"[A-Za-z_$À-ÿ][\w$]*", n)])
            K = q[0].split()
        return start, pick(word, [(n, n, "") for k in K for n in MEMBERS.get(k, ())])
    if not force and len(word) < 2 or re.search(r"[\d.]$", head[:start]) or re.search(r"\b(?:const|let|var|function|class)\s*$", head[:start]):
        return start, []
    mine = [(text[a:b], text[a:b], "Variable") for a, b, k in tokens(text) if k in ("word", "fun") and not a <= start < b and b - a > 2 and text[a - 1:a] != "."]
    known = {q.rstrip("(") for q in GLOBAL}
    return start, pick(word, [(n, n, "") for n in GLOBAL] + [q for q in mine if q[0] not in known] + [(n, n, "") for n in sorted(KEYWORDS)])


def pick(word, items):
    """Ce qui commence pareil d'abord, puis ce qui contient le mot ; rien si le mot est déjà complet"""
    w, out, seen = word.casefold(), [], set()
    for rank in (lambda s: s.startswith(word), lambda s: s.casefold().startswith(w), lambda s: len(w) > 1 and w in s.casefold()):
        for q in items:
            if q[0] not in seen and rank(q[0]):
                seen.add(q[0])
                out.append(q)
    return [] if out and out[0][0].rstrip("(") == word else out[:FEW]


def accept(field, start, item):
    """Écrit la proposition à la place du début de mot"""
    _show, s, kind = item
    text, b = field.text, field.b
    quote = text[start - 1:start]
    if text_field.inside(text, b) == "str" and quote in tuple("\"'`") and quote:
        s = s.replace("\\", "\\\\").replace(quote, "\\" + quote)
        end = b
        while end < len(text) and text[end] not in quote + "\n":      # le reste de l'ancien nom part avec
            end += 1
        shut = text[end:end + 1] == quote
        at = start + len(s) + 1
        field.put(start, end + shut, s + quote, None, at, at)
        after = text[end + shut:]
        if after[:1] == ")":                            # la parenthèse posée toute seule : on passe derrière
            field.go(at + 1)
        return
    end = b + len(re.match(r"[\w$]*", text[b:])[0])
    if s.endswith("("):
        if text[end:end + 1] == "(":
            field.put(start, end, s[:-1], None, start + len(s), start + len(s))
            return
        at = start + len(s)
        field.put(start, end, s + ")", None, at, at)
        field.auto.append(at)
        return
    field.put(start, end, s)
