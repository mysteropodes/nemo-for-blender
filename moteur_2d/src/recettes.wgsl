// Une matière du kit, calculée par la carte. Le côté Blender écrit la fonction recette() (nemo_kit/recettes_2d.py) ; ici, ce dont elle se sert.
// Le hasard, les nuages et les cellules suivent ceux de Blender (gpu_shader_common_hash, material_noise, material_voronoi ; GPL-2.0-or-later, Blender Authors ; cellules : MIT, Inigo Quilez).

struct Source {
    taille: vec2<f32>,      // en points
    zoom: vec2<f32>,        // de 0 à 1 sur l'image : × zoom + place donne des points
    place: vec2<f32>,
    codee: f32,             // 1 : couleurs codées en sRGB ; 2 : aussi, et à multiplier par l'opacité avant d'en mêler deux points
    faite: f32,             // 1 : couleurs multipliées par l'opacité
}

struct Reglage {
    taille: vec2<f32>,
    finesse: f32,           // lectures par point et par côté
    fixe: f32,              // 1 : toutes ces lectures prennent le même point de l'image
    sources: array<Source, 4>,
}

struct Endroit {
    uv: vec3<f32>,
    cadre: vec3<f32>,
    ou: vec3<f32>,
    fenetre: vec3<f32>,     // un tirage différent à chaque lecture, comme l'échantillon de Blender
    a: vec4<f32>,
    b: vec4<f32>,
    c: vec4<f32>,
}

@group(0) @binding(0) var<uniform> r: Reglage;
@group(0) @binding(1) var<storage, read> V: array<vec4<f32>>;
@group(0) @binding(2) var<storage, read> sommets: array<f32>;
@group(0) @binding(3) var s0: texture_2d<f32>;
@group(0) @binding(4) var s1: texture_2d<f32>;
@group(0) @binding(5) var s2: texture_2d<f32>;
@group(0) @binding(6) var s3: texture_2d<f32>;

const LARGE = 22u;          // nombres par sommet : place, uv, cadre, où, trois fois quatre valeurs de la surface, puis l'éloignement (qui multiplie la place) et ce qui dépasse le plan le plus proche

struct Bout {
    @builtin(position) place: vec4<f32>,
    @location(0) un: vec4<f32>,
    @location(1) deux: vec4<f32>,
    @location(2) a: vec4<f32>,
    @location(3) b: vec4<f32>,
    @location(4) c: vec4<f32>,
}

@vertex
fn sommet(@builtin(vertex_index) n: u32) -> Bout {
    let i = n * LARGE;
    let p = vec2(sommets[i], sommets[i + 1u]) / r.taille;
    var q: Bout;
    let w = sommets[i + 20u];
    q.place = vec4(p.x * 2.0 - w, w - p.y * 2.0, sommets[i + 21u], w);
    q.un = vec4(sommets[i + 2u], sommets[i + 3u], sommets[i + 4u], sommets[i + 5u]);
    q.deux = vec4(sommets[i + 6u], sommets[i + 7u], 0.0, 0.0);
    q.a = vec4(sommets[i + 8u], sommets[i + 9u], sommets[i + 10u], sommets[i + 11u]);
    q.b = vec4(sommets[i + 12u], sommets[i + 13u], sommets[i + 14u], sommets[i + 15u]);
    q.c = vec4(sommets[i + 16u], sommets[i + 17u], sommets[i + 18u], sommets[i + 19u]);
    return q;
}

/// Ce que vaut une part carrée d'un point. coin : où elle commence ; part : son côté ; n : lectures par côté
fn moyenne(q: Bout, coin: vec2<f32>, part: f32, n: i32) -> vec4<f32> {
    let x1 = dpdx(q.un); let y1 = dpdy(q.un);
    let x2 = dpdx(q.deux); let y2 = dpdy(q.deux);
    let xa = dpdx(q.a); let ya = dpdy(q.a);
    var s = vec4(0.0);
    for (var j = 0; j < n; j += 1) {
        for (var i = 0; i < n; i += 1) {
            let d = coin + (vec2(f32(i), f32(j)) + 0.5) * part / f32(n) - 0.5;
            let un = q.un + x1 * d.x + y1 * d.y;
            let deux = q.deux + x2 * d.x + y2 * d.y;
            let uv = select(un.xy, q.un.xy, r.fixe > 0.5);
            let c = recette(Endroit(vec3(uv, 0.0), vec3(un.zw, 0.0), vec3(deux.xy, 0.0), vec3((q.place.xy + d) / r.taille, 0.0), q.a + xa * d.x + ya * d.y, q.b, q.c));
            let a = clamp(c.a, 0.0, 1.0);
            s += vec4(clamp(c.rgb, vec3(0.0), vec3(1.0)) * a, a);
        }
    }
    return s / f32(n * n);
}

@fragment
fn point(q: Bout) -> @location(0) vec4<f32> {
    return moyenne(q, vec2(0.0), 1.0, i32(r.finesse));
}

/// Des faces qui se recouvrent se départagent quart de point par quart de point : bord à bord, elles ne laissent pas de fil
@fragment
fn quart(q: Bout, @builtin(sample_index) e: u32) -> @location(0) vec4<f32> {
    return moyenne(q, vec2(f32(e & 1u), f32(e >> 1u)) * 0.5, 0.5, max(1, i32(r.finesse) / 2));
}

// ---------------------------------------------------------------- les images
fn dec(c: vec3<f32>) -> vec3<f32> {
    return select(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, c <= vec3(0.04045));
}

fn cru(k: u32, p: vec2<i32>) -> vec4<f32> {
    let i = r.sources[k];
    let q = clamp(p, vec2(0), vec2<i32>(i.taille) - 1);
    var c: vec4<f32>;
    switch k {
        case 0u: { c = textureLoad(s0, q, 0); }
        case 1u: { c = textureLoad(s1, q, 0); }
        case 2u: { c = textureLoad(s2, q, 0); }
        default: { c = textureLoad(s3, q, 0); }
    }
    if i.codee > 0.5 { c = vec4(dec(c.rgb), c.a); }
    if i.codee > 1.5 { c = vec4(c.rgb * c.a, c.a); }
    return c;
}

/// bord : 0 rien au-dehors, 1 les bords se prolongent, 2 en carreaux. net : le point le plus proche
fn lis(k: u32, uv: vec3<f32>, bord: u32, net: bool) -> vec4<f32> {
    if r.sources[k].faite > 0.5 && all(uv.xy >= vec2(0.0)) && all(uv.xy <= vec2(1.0)) {     // au bord, une matière adoucie est réduite : on y suit sa pente
        let m = 0.5 / r.sources[k].taille;
        let c = clamp(uv.xy, m, 1.0 - m);
        if any(c != uv.xy) { return max(2.0 * lis1(k, c, 1u, false) - lis1(k, 2.0 * c - uv.xy, 1u, false), vec4(0.0)); }
    }
    return lis1(k, uv.xy, bord, net);
}

fn lis1(k: u32, uv: vec2<f32>, bord: u32, net: bool) -> vec4<f32> {
    let i = r.sources[k];
    var u = uv;
    if bord == 2u { u -= floor(u); }
    let dehors = bord == 0u && (any(u < vec2(-1e-6)) || any(u > vec2(1.000001)));
    let p = vec2(u.x, 1.0 - u.y) * i.zoom + i.place;
    var c: vec4<f32>;
    if net {
        c = cru(k, vec2<i32>(floor(p + vec2(1e-3, -1e-3))));
    } else {
        let q = p - 0.5;
        let a = floor(q + 1e-3);
        let f = clamp(q - a, vec2(0.0), vec2(1.0));
        let b = vec2<i32>(a);
        if bord == 2u && i.faite < 0.5 {
            let t = vec2<i32>(i.taille);
            let v = (b % t + t) % t;
            let w = (v + 1) % t;
            c = mix(mix(cru(k, v), cru(k, vec2(w.x, v.y)), f.x), mix(cru(k, vec2(v.x, w.y)), cru(k, w), f.x), f.y);
        } else {
            c = mix(mix(cru(k, b), cru(k, b + vec2(1, 0)), f.x), mix(cru(k, b + vec2(0, 1)), cru(k, b + vec2(1, 1)), f.x), f.y);
        }
    }
    if i.codee > 1.5 { c = vec4(divise3(c.rgb, vec3(c.a)), c.a); }
    if dehors { c.a = 0.0; if i.faite > 0.5 { c = vec4(0.0); } }
    return c;
}

// ---------------------------------------------------------------- les calculs
const POIDS = vec3<f32>(0.2126, 0.7152, 0.0722);

fn divise(a: f32, b: f32) -> f32 { return select(0.0, a / select(b, 1.0, b == 0.0), b != 0.0); }
fn divise3(a: vec3<f32>, b: vec3<f32>) -> vec3<f32> { return vec3(divise(a.x, b.x), divise(a.y, b.y), divise(a.z, b.z)); }
fn reste(a: f32, b: f32) -> f32 { return select(0.0, a - floor(divise(a, b)) * b, b != 0.0); }
fn aller_retour(a: f32, b: f32) -> f32 { return select(0.0, abs(fract((a - b) / select(b * 2.0, 1.0, b == 0.0)) * b * 2.0 - b), b != 0.0); }
fn puissance(a: f32, b: f32) -> f32 {
    if b == 0.0 { return 1.0; }
    if a < 0.0 {
        if b != round(b) { return 0.0; }
        return pow(-a, b) * select(1.0, -1.0, abs(b) % 2.0 == 1.0);
    }
    return select(pow(a, b), 0.0, a == 0.0);
}
fn logarithme(a: f32, b: f32) -> f32 { return divise(log(max(a, 1e-30)), log(max(b, 1e-30))); }
fn gamma1(c: f32, g: f32) -> f32 { return select(c, pow(max(c, 1e-30), g), c > 0.0); }
fn gamma3(c: vec3<f32>, g: f32) -> vec3<f32> { return vec3(gamma1(c.x, g), gamma1(c.y, g), gamma1(c.z, g)); }

fn teinte(c: vec3<f32>, t: f32, sat: f32, val: f32, k: f32) -> vec3<f32> {
    let haut = max(c.r, max(c.g, c.b));
    let d = haut - min(c.r, min(c.g, c.b));
    var h = 0.0;
    if d > 0.0 {
        if haut == c.r { h = (c.g - c.b) / d; } else if haut == c.g { h = 2.0 + (c.b - c.r) / d; } else { h = 4.0 + (c.r - c.g) / d; }
        h = fract(h / 6.0);
    }
    let s = clamp(select(0.0, d / select(haut, 1.0, haut == 0.0), haut > 0.0) * sat, 0.0, 1.0);
    let q = abs(fract(vec3(h + t + 0.5) - vec3(0.0, 1.0 / 3.0, 2.0 / 3.0)) * 6.0 - 3.0) - 1.0;
    let v = max(haut * val * (1.0 - s * (1.0 - clamp(q, vec3(0.0), vec3(1.0)))), vec3(0.0));
    return c + (v - c) * k;
}

fn pivote(p: vec3<f32>, m: vec3<f32>, t: f32) -> vec3<f32> {
    let q = p - m;
    return vec3(q.x * cos(t) - q.y * sin(t), q.x * sin(t) + q.y * cos(t), q.z) + m;
}

/// Une suite de n valeurs rangées à partir de i, lue entre 0 et 1
fn table(i: u32, n: u32, t: f32) -> vec4<f32> {
    let p = clamp(t, 0.0, 1.0) * f32(n - 1u);
    let a = min(u32(p), n - 2u);
    return mix(V[i + a], V[i + a + 1u], p - f32(a));
}

fn courbes(i: u32, c: vec3<f32>) -> vec3<f32> {
    let k = vec3(table(i, 256u, c.r).w, table(i, 256u, c.g).w, table(i, 256u, c.b).w);
    return vec3(table(i, 256u, k.r).x, table(i, 256u, k.g).y, table(i, 256u, k.b).z);
}

/// Un dégradé de n couleurs (rouge, vert, bleu, place)
fn degrade(i: u32, n: u32, t: f32, saute: bool) -> vec3<f32> {
    var c = V[i];
    if t <= c.w { return c.rgb; }
    for (var k = 1u; k < n; k += 1u) {
        let d = V[i + k];
        if t < d.w {
            if saute { return c.rgb; }
            return mix(c.rgb, d.rgb, (t - c.w) / max(d.w - c.w, 1e-9));
        }
        c = d;
    }
    return c.rgb;
}

// ---------------------------------------------------------------- le hasard
fn tourne(x: u32, k: u32) -> u32 { return (x << k) | (x >> (32u - k)); }

fn finit(a0: u32, b0: u32, c0: u32) -> u32 {
    var a = a0; var b = b0; var c = c0;
    c ^= b; c -= tourne(b, 14u);
    a ^= c; a -= tourne(c, 11u);
    b ^= a; b -= tourne(a, 25u);
    c ^= b; c -= tourne(b, 16u);
    a ^= c; a -= tourne(c, 4u);
    b ^= a; b -= tourne(a, 14u);
    c ^= b; c -= tourne(b, 24u);
    return c;
}

fn hache1(x: u32) -> u32 { let s = 0xdeadbeefu + 17u; return finit(s + x, s, s); }
fn hache2(x: u32, y: u32) -> u32 { let s = 0xdeadbeefu + 21u; return finit(s + x, s + y, s); }
fn hache3(x: u32, y: u32, z: u32) -> u32 { let s = 0xdeadbeefu + 25u; return finit(s + x, s + y, s + z); }
fn hache4(x: u32, y: u32, z: u32, w: u32) -> u32 {
    let s = 0xdeadbeefu + 29u;
    var a = s + x; var b = s + y; var c = s + z;
    a -= c; a ^= tourne(c, 4u); c += b;
    b -= a; b ^= tourne(a, 6u); a += c;
    c -= b; c ^= tourne(b, 8u); b += a;
    a -= c; a ^= tourne(c, 16u); c += b;
    b -= a; b ^= tourne(a, 19u); a += c;
    c -= b; c ^= tourne(b, 4u); b += a;
    return finit(a + w, b, c);
}

fn part(k: u32) -> f32 { return f32(k) / 4294967295.0; }
// + 0.0 : zéro négatif et zéro doivent donner le même tirage que dans Blender, où il garde son signe ; bitcast le garde aussi
fn h1(k: f32) -> f32 { return part(hache1(bitcast<u32>(k))); }
fn h2(k: vec2<f32>) -> f32 { let u = bitcast<vec2<u32>>(k); return part(hache2(u.x, u.y)); }
fn h3(k: vec3<f32>) -> f32 { let u = bitcast<vec3<u32>>(k); return part(hache3(u.x, u.y, u.z)); }
fn h4(k: vec4<f32>) -> f32 { let u = bitcast<vec4<u32>>(k); return part(hache4(u.x, u.y, u.z, u.w)); }
fn hasard1(k: f32) -> vec3<f32> { return vec3(h1(k), h2(vec2(k, 1.0)), h2(vec2(k, 2.0))); }
fn hasard2(k: vec2<f32>) -> vec3<f32> { return vec3(h2(k), h3(vec3(k, 1.0)), h3(vec3(k, 2.0))); }
fn hasard3(k: vec3<f32>) -> vec3<f32> { return vec3(h3(k), h4(vec4(k, 1.0)), h4(vec4(k, 2.0))); }
fn hasard4(k: vec4<f32>) -> vec3<f32> { return vec3(h4(k), h4(k.zxwy), h4(k.wzyx)); }

// ---------------------------------------------------------------- les nuages
fn fondu(t: vec4<f32>) -> vec4<f32> { return t * t * t * (t * (t * 6.0 - 15.0) + 10.0); }
fn envers(v: f32, h: u32) -> f32 { return select(v, -v, h != 0u); }

fn pente3(hache: u32, p: vec3<f32>) -> f32 {
    let h = hache & 15u;
    let u = select(p.y, p.x, h < 8u);
    let v = select(select(p.z, p.x, h == 12u || h == 14u), p.y, h < 4u);
    return envers(u, h & 1u) + envers(v, h & 2u);
}

fn pente4(hache: u32, p: vec4<f32>) -> f32 {
    let h = hache & 31u;
    return envers(select(p.y, p.x, h < 24u), h & 1u) + envers(select(p.z, p.y, h < 16u), h & 2u) + envers(select(p.w, p.z, h < 8u), h & 4u);
}

/// Le nuage de Blender, de -1 à 1, à trois ou quatre dimensions
fn nuage(q: vec4<f32>, quatre: bool) -> f32 {
    let p = q % 100000.0;
    let a = floor(p);
    let f = p - a;
    let i = vec4<i32>(a);
    let k = fondu(f);
    var s = 0.0;
    let fin = select(8u, 16u, quatre);
    for (var n = 0u; n < fin; n += 1u) {
        let d = vec4(n & 1u, (n >> 1u) & 1u, (n >> 2u) & 1u, n >> 3u);
        let e = f - vec4<f32>(d);
        let c = vec4<u32>(i) + d;
        let w = select(1.0 - k, k, d == vec4(1u));
        let g = select(pente3(hache3(c.x, c.y, c.z), e.xyz), pente4(hache4(c.x, c.y, c.z, c.w), e) * w.w, quatre);
        s += w.x * w.y * w.z * g;
    }
    return s * select(0.9820, 0.8344, quatre);
}

fn fbm(p: vec4<f32>, quatre: bool, detail0: f32, rude: f32, lacune: f32, borne: bool) -> f32 {
    let detail = clamp(detail0, 0.0, 15.0);
    let doux = max(rude, 0.0);
    var fois = 1.0; var amp = 1.0; var plus = 0.0; var s = 0.0;
    for (var i = 0; i <= i32(detail); i += 1) {
        s += nuage(p * fois, quatre) * amp;
        plus += amp;
        amp *= doux;
        fois *= lacune;
    }
    let reste = detail - floor(detail);
    if reste == 0.0 { return select(s, 0.5 * s / plus + 0.5, borne); }
    let t = s + nuage(p * fois, quatre) * amp;
    return select(mix(s, t, reste), mix(0.5 * s / plus + 0.5, 0.5 * t / (plus + amp) + 0.5, reste), borne);
}

fn ailleurs(n: f32) -> vec4<f32> { return 100.0 + 100.0 * vec4(h2(vec2(n, 0.0)), h2(vec2(n, 1.0)), h2(vec2(n, 2.0)), h2(vec2(n, 3.0))); }

fn nuages(q: vec4<f32>, quatre: bool, detail: f32, rude: f32, lacune: f32, tord: f32, borne: bool, couleurs: bool) -> vec3<f32> {
    var p = q;
    if tord != 0.0 {
        p += vec4(nuage(q + ailleurs(0.0), quatre), nuage(q + ailleurs(1.0), quatre), nuage(q + ailleurs(2.0), quatre), select(0.0, nuage(q + ailleurs(3.0), quatre), quatre)) * tord;
    }
    let v = fbm(p, quatre, detail, rude, lacune, borne);
    if !couleurs { return vec3(v); }
    let k = select(3.0, 4.0, quatre);
    return vec3(v, fbm(p + ailleurs(k), quatre, detail, rude, lacune, borne), fbm(p + ailleurs(k + 1.0), quatre, detail, rude, lacune, borne));
}

// ---------------------------------------------------------------- les cellules
fn semis(k: vec3<i32>) -> vec3<f32> {
    var v = k * 1664525 + 1013904223;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    v = v ^ (v >> vec3(16u));
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    return vec3<f32>(v & vec3(0x7fffffff)) * (1.0 / 2147483647.0);
}

struct Cellule { loin: f32, couleur: vec3<f32>, place: vec3<f32> }

fn cellule(p: vec3<f32>, sort: f32) -> Cellule {
    let a = floor(p);
    let f = p - a;
    let i = vec3<i32>(a);
    var c = Cellule(1e30, vec3(0.0), vec3(0.0));
    var qui = vec3(0);
    for (var n = 0; n < 27; n += 1) {
        let d = vec3(n % 3, (n / 3) % 3, n / 9) - 1;
        let e = vec3<f32>(d) + semis(i + d) * sort;
        let l = distance(e, f);
        if l < c.loin { c.loin = l; c.place = e; qui = d; }
    }
    c.couleur = semis(i + qui);
    c.place += a;
    return c;
}

fn bord_cellule(p: vec3<f32>, sort: f32) -> f32 {
    let a = floor(p);
    let f = p - a;
    let i = vec3<i32>(a);
    var pres = vec3(0.0);
    var l = 1e30;
    for (var n = 0; n < 27; n += 1) {
        let d = vec3(n % 3, (n / 3) % 3, n / 9) - 1;
        let e = vec3<f32>(d) + semis(i + d) * sort - f;
        if dot(e, e) < l { l = dot(e, e); pres = e; }
    }
    l = 1e30;
    for (var n = 0; n < 27; n += 1) {
        let d = vec3(n % 3, (n / 3) % 3, n / 9) - 1;
        let e = vec3<f32>(d) + semis(i + d) * sort - f;
        let q = e - pres;
        if dot(q, q) > 1e-4 { l = min(l, dot((pres + e) * 0.5, normalize(q))); }
    }
    return l;
}

