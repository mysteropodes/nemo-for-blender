// Un modèle : ses os, sa matière (métal et rugosité), la lumière de l'ambiance, et des lampes avec leurs ombres.
struct Vue { projection: mat4x4f, oeil: vec4f, tour: mat3x3f, sh: array<vec4f, 4>, force: vec4f }       // force : celle de l'ambiance, combien de lampes, combien de plans
struct Place { matrice: mat4x4f, normale: mat3x3f, os: vec4u }                                          // os : le premier, s'il y en a, vue dans un miroir, son opacité
struct Lampe { place: vec4f, axe: vec4f, droite: vec4f, couleur: vec4f, cone: vec4f, ombre: vec4f }     // voir CONTRAT.md
struct Prise { a: vec4f, b: vec4f }                                                                     // où lire une image : deux lignes de sa matrice, son bord, son canal
struct Matiere { couleur: vec4f, emission: vec4f, reste: vec4f, quoi: vec4u, prises: array<Prise, 6> }  // reste : rugueux, métal, relief, reflet de face ; quoi : images, une seule face, seuil
struct Passe { matrice: mat4x4f, rang: vec4i }

@group(0) @binding(0) var<uniform> vue: Vue;
@group(0) @binding(1) var<storage, read> places: array<Place>;
@group(0) @binding(2) var<storage, read> os: array<mat4x4f>;
@group(0) @binding(3) var ciel: texture_2d<f32>;
@group(0) @binding(4) var table: texture_2d<f32>;
@group(0) @binding(5) var tourne: sampler;
@group(0) @binding(6) var borne: sampler;
@group(0) @binding(7) var<storage, read> lampes: array<Lampe>;
@group(0) @binding(8) var<storage, read> vers_ombre: array<mat4x4f>;
@group(0) @binding(9) var<storage, read> plans: array<vec4f>;
@group(0) @binding(10) var reflets: texture_2d<f32>;
@group(1) @binding(0) var<uniform> matiere: Matiere;
@group(1) @binding(1) var i_couleur: texture_2d<f32>;
@group(1) @binding(2) var i_rugueux: texture_2d<f32>;
@group(1) @binding(3) var i_metal: texture_2d<f32>;
@group(1) @binding(4) var i_relief: texture_2d<f32>;
@group(1) @binding(5) var i_emission: texture_2d<f32>;
@group(1) @binding(6) var i_opacite: texture_2d<f32>;
@group(1) @binding(7) var repete: sampler;
@group(2) @binding(0) var<uniform> passe: Passe;
@group(3) @binding(0) var ombre: texture_depth_2d_array;
@group(3) @binding(1) var compare: sampler_comparison;

struct Point { @location(0) p: vec3f, @location(1) n: vec3f, @location(2) uv: vec2f, @location(3) qui: vec4u, @location(4) poids: vec4f }
struct Sort { @builtin(position) position: vec4f, @location(0) p: vec3f, @location(1) n: vec3f, @location(2) uv: vec2f, @location(3) @interpolate(flat) rang: u32 }

fn pose(v: Point, rang: u32) -> Sort {
    let l = places[rang];
    var p = vec4f(v.p, 1.0);
    var n = v.n;
    if (l.os.y > 0u) {
        let b = l.os.x;
        let m = os[b + v.qui.x] * v.poids.x + os[b + v.qui.y] * v.poids.y + os[b + v.qui.z] * v.poids.z + os[b + v.qui.w] * v.poids.w;
        p = vec4f((m * p).xyz, 1.0);
        n = (m * vec4f(n, 0.0)).xyz;
    }
    let q = l.matrice * p;
    return Sort(q, q.xyz, l.normale * n, v.uv, rang);
}
// Blender compte la profondeur de -1 à 1, la carte de 0 à 1
fn borner(p: vec4f) -> vec4f { return vec4f(p.xy, (p.z + p.w) * 0.5, p.w); }

@vertex fn sommet(v: Point, @builtin(instance_index) rang: u32) -> Sort {
    var s = pose(v, rang);
    s.position = borner(passe.matrice * vec4f(s.p, 1.0));
    return s;
}

fn place_ciel(d: vec3f) -> vec2f {
    return vec2f(0.5 - atan2(d.y, d.x) / 6.2831853, 0.5 - asin(clamp(d.z, -1.0, 1.0)) / 3.1415927);
}
fn diffus(n: vec3f) -> vec3f { return max(vue.sh[0].rgb + vue.sh[1].rgb * n.y + vue.sh[2].rgb * n.z + vue.sh[3].rgb * n.x, vec3f(0.0)); }

// ---------------------------------------------------------------- les images
fn a(k: u32) -> bool { return (matiere.quoi.x & (1u << k)) != 0u; }
/// l’écran et nos images se lisent de haut en bas
fn ou(k: u32, uv: vec2f) -> vec2f {
    let q = matiere.prises[k];
    return vec2f(dot(q.a.xyz, vec3f(uv, 1.0)), 1.0 - dot(q.b.xyz, vec3f(uv, 1.0)));
}
fn lit(t: texture_2d<f32>, k: u32, uv: vec2f) -> vec4f {
    var q = ou(k, uv);
    let dx = dpdx(q); let dy = dpdy(q);
    let bord = u32(matiere.prises[k].a.w);
    let taille = vec2f(textureDimensions(t));
    if ((bord & 1u) != 0u) { q = clamp(q, 0.5 / taille, 1.0 - 0.5 / taille); }
    if ((bord & 2u) != 0u) { return textureSampleLevel(t, repete, (floor(q * taille) + 0.5) / taille, 0.0); }
    return textureSampleGrad(t, repete, q, dx, dy);
}
/// un nombre tiré d'une image : un de ses canaux, ou sa clarté
fn nombre(t: vec4f, k: u32) -> f32 {
    let c = u32(matiere.prises[k].b.w);
    if (c < 4u) { return t[c]; }
    return dot(t.rgb, vec3f(0.2126, 0.7152, 0.0722));
}
fn opacite(uv: vec2f) -> f32 {
    if (a(5u)) { return matiere.couleur.a * nombre(lit(i_opacite, 5u, uv), 5u); }
    return matiere.couleur.a;
}
fn bosses(n: vec3f, p: vec3f, uv: vec2f) -> vec3f {
    let q = ou(3u, uv);
    let dp1 = dpdx(p); let dp2 = dpdy(p); let du1 = dpdx(q); let du2 = dpdy(q);
    let t = cross(dp2, n) * du1.x + cross(n, dp1) * du2.x;
    let b = cross(dp2, n) * du1.y + cross(n, dp1) * du2.y;
    let k = inverseSqrt(max(max(dot(t, t), dot(b, b)), 1e-20));
    let c = lit(i_relief, 3u, uv).xyz * 2.0 - 1.0;
    let f = matiere.reste.z;
    return normalize(t * k * -c.x * f + b * k * c.y * f + n * mix(1.0, c.z, f));
}

// ---------------------------------------------------------------- les lampes
/// la profondeur d'une ombre, en unités de la scène, depuis la lampe
fn loin(z: f32, l: Lampe) -> f32 {
    if (l.place.w < 0.5) { return z * l.cone.z; }
    return l.cone.z * l.cone.w / (l.cone.w - z * (l.cone.w - l.cone.z));
}
/// la part de lumière qui arrive ici. Loin de ce qui la cache, une ombre s'adoucit
fn eclaire(l: Lampe, p: vec3f, n: vec3f, d: f32) -> f32 {
    if (l.ombre.x < 0.0) { return 1.0; }
    var rang = u32(l.ombre.x);
    if (l.place.w > 0.5 && l.place.w < 1.5) {
        let v = p - l.place.xyz; let c = abs(v);
        if (c.x >= c.y && c.x >= c.z) { rang += select(1u, 0u, v.x > 0.0); }
        else if (c.y >= c.z) { rang += select(3u, 2u, v.y > 0.0); }
        else { rang += select(5u, 4u, v.z > 0.0); }
    }
    let large = select(1.0, d, l.place.w > 0.5);                        // ce que couvre l'image de l'ombre à cette distance
    let h = vers_ombre[rang] * vec4f(p + n * l.ombre.y * large * 1.5, 1.0);
    let q = h.xyz / h.w;
    let uv = vec2f(q.x, -q.y) * 0.5 + 0.5;
    if (any(uv < vec2f(0.0)) || any(uv > vec2f(1.0)) || q.z > 1.0) { return 1.0; }
    let z = (q.z + 1.0) * 0.5;
    let ici = loin(z, l);
    let pas = 1.0 / f32(textureDimensions(ombre).x);
    let vaste = max(l.ombre.z * select(ici, 2.0 / ici, l.place.w > 0.5) * 0.25, pas);
    var s = 0.0; var c = 0.0;
    for (var i = 0; i < 16; i++) {
        let k = tour_de(i, 16.0) * vaste;
        let t = textureLoad(ombre, vec2i(clamp(uv + k, vec2f(0.0), vec2f(0.9999)) / pas), rang, 0);
        if (t < z - 0.00002) { s += loin(t, l); c += 1.0; }
    }
    if (c == 0.0) { return 1.0; }
    let avant = s / c;
    var r = l.ombre.z * (ici - avant);
    if (l.place.w > 0.5) { r = r / max(avant * ici, 1e-9); }
    r = clamp(r, pas, 0.1);
    var e = 0.0;
    for (var i = 0; i < 24; i++) { e += textureSampleCompareLevel(ombre, compare, uv + tour_de(i, 24.0) * r, rang, z - 0.00002); }
    return e / 24.0;
}
fn tour_de(i: i32, n: f32) -> vec2f {
    let t = f32(i) * 2.3999632;
    return vec2f(cos(t), sin(t)) * sqrt((f32(i) + 0.5) / n);
}

/// la part d'une lampe ronde dans ce que reflète la matière. D'après EEVEE (eevee_ltc_lib, licence GPL), lui-même d'après « Real-Time Polygonal-Light Shading with Linearly Transformed Cosines » (Heitz, Dupuy, Hill, Neubelt, 2016)
fn reflet_rond(n: vec3f, v: vec3f, l: vec3f, rayon: f32, nv: f32, rugueux: f32) -> f32 {
    let q = textureSampleLevel(reflets, borne, vec2f(rugueux, sqrt(1.0 - nv)) * (63.0 / 64.0) + 0.5 / 64.0, 0.0);
    var t1 = v - n * dot(n, v);
    if (dot(t1, t1) < 1e-8) { t1 = cross(n, select(vec3f(1.0, 0.0, 0.0), vec3f(0.0, 1.0, 0.0), abs(n.x) > 0.9)); }
    t1 = normalize(t1);
    let t2 = cross(n, t1);
    let haut = normalize(cross(l, select(vec3f(0.0, 0.0, 1.0), vec3f(1.0, 0.0, 0.0), abs(l.z) > 0.9)));
    let bord = cross(l, haut);
    let m = mat3x3f(vec3f(q.x, 0.0, q.y), vec3f(0.0, 1.0, 0.0), vec3f(q.z, 0.0, q.w)) * transpose(mat3x3f(t1, t2, n));
    let c = m * l;
    var a1 = m * (haut * rayon); var a2 = m * (bord * rayon);
    let d11 = dot(a1, a1); let d22 = dot(a2, a2); let d12 = dot(a1, a2);
    var a: f32; var ib: f32;
    if (abs(d12) / sqrt(d11 * d22) > 0.0007) {
        let tr = d11 + d22; let det = sqrt(max(d11 * d22 - d12 * d12, 0.0));
        let x = 0.5 * sqrt(max(tr - 2.0 * det, 0.0)); let y = 0.5 * sqrt(tr + 2.0 * det);
        let grand = (x + y) * (x + y); let petit = (x - y) * (x - y);
        var b1: vec3f; var b2: vec3f;
        if (d11 > d22) { b1 = d12 * a1 + (grand - d11) * a2; b2 = d12 * a1 + (petit - d11) * a2; }
        else { b1 = d12 * a2 + (grand - d22) * a1; b2 = d12 * a2 + (petit - d22) * a1; }
        a = 1.0 / grand; ib = petit; a1 = normalize(b1); a2 = normalize(b2);
    } else { a = 1.0 / d11; ib = d22; a1 *= sqrt(a); a2 *= inverseSqrt(ib); }
    var a3 = normalize(cross(a1, a2));
    if (dot(c, a3) < 0.0) { a3 = -a3; }
    let il = 1.0 / dot(a3, c);
    let x0 = dot(a1, c) * il; let y0 = dot(a2, c) * il;
    let ab = a * ib; ib *= il * il;
    let t = 1.0 + x0 * x0; let c0 = ab * ib;
    let e = racines(vec4f(c0, ab * (t + y0 * y0) - c0 - ib, ib - ab * t - (1.0 + y0 * y0), 1.0));
    let vers = normalize(mat3x3f(a1, a2, a3) * vec3f(ab * x0 / (ab - e.y), y0 / (1.0 - e.y), 1.0));
    let l1 = inverseSqrt(-e.z / e.y); let l2 = inverseSqrt(-e.x / e.y);
    let f = clamp(l1 * l2 * inverseSqrt((1.0 + l1 * l1) * (1.0 + l2 * l2)), 0.0, 1.0);
    return f * max((f * f + vers.z) / (f + 1.0), 0.0);                // ce qui passe sous l'horizon ne compte pas
}
/// les trois racines d'une équation du troisième degré
fn racines(q: vec4f) -> vec3f {
    let d0 = q.x / q.w; let c1 = q.y / q.w / 3.0; let b1 = q.z / q.w / 3.0;
    let d = vec3f(-b1 * b1 + c1, -c1 * b1 + d0, dot(vec2f(b1, -c1), vec2f(d0, c1)));
    let s = sqrt(max(dot(vec2f(4.0 * d.x, -d.y), d.zy), 0.0));
    let u = atan2(s, -(-2.0 * b1 * d.x + d.y)) / 3.0; let ra = 2.0 * sqrt(max(-d.x, 0.0));
    let x1 = ra * cos(u); let x3 = ra * cos(u + 2.0943951);
    let xl = vec2f(select(x3, x1, x1 + x3 > 2.0 * b1) - b1, 1.0);
    let w = atan2(d0 * s, -(-d0 * d.y + 2.0 * c1 * d.z)) / 3.0; let rd = 2.0 * sqrt(max(-d.z, 0.0));
    let y1 = rd * cos(w); let y3 = rd * cos(w + 2.0943951);
    let xs = vec2f(-d0, select(y3, y1, y1 + y3 < 2.0 * c1) + c1);
    let e = xl.y * xs.y; let f = -xl.x * xs.y - xl.y * xs.x; let g = xl.x * xs.x;
    let r = vec3f(xs.x / xs.y, (c1 * f - b1 * g) / (-b1 * f + c1 * e), xl.x / xl.y);
    if (r.x < r.y && r.x < r.z) { return r.yxz; }
    if (r.z < r.x && r.z < r.y) { return r.xzy; }
    return r;
}

// ---------------------------------------------------------------- la couleur d'un point
struct Peint { @location(0) couleur: vec4f, @builtin(sample_mask) garde: u32 }

/// Les points de ce morceau de l'image qui sont dans la tranche demandée : devant ce plan-là, et derrière tous les suivants
fn dedans(p: vec3f) -> u32 {
    let n = i32(vue.force.z);
    if (n == 0 || passe.rang.y > 0) { return 15u; }
    let dx = dpdx(p); let dy = dpdy(p);
    var coins = array<vec2f, 4>(vec2f(-0.125, -0.375), vec2f(0.375, -0.125), vec2f(-0.375, 0.125), vec2f(0.125, 0.375));
    var out = 0u;
    for (var k = 0u; k < 4u; k++) {
        let q = vec4f(p + dx * coins[k].x + dy * coins[k].y, 1.0);
        var rang = -1;
        for (var i = n - 1; i >= 0; i--) { if (dot(plans[i], q) > 0.0) { rang = i; break; } }
        if (rang == passe.rang.x) { out |= 1u << k; }
    }
    return out;
}
fn troue(x: f32) -> u32 {
    let seuil = bitcast<f32>(matiere.quoi.z);
    if (seuil < 0.0) { return 15u; }
    let c = clamp((x - seuil) / max(fwidth(x), 1e-5) + 0.5, 0.0, 1.0);
    var m = array<u32, 5>(0u, 1u, 9u, 11u, 15u);
    return m[u32(c * 4.0 + 0.5)];
}

@fragment fn silhouette(s: Sort, @builtin(front_facing) devant: bool) -> @builtin(sample_mask) u32 {
    let m = troue(opacite(s.uv));
    if (m == 0u || (matiere.quoi.y > 0u && devant == (places[s.rang].os.z > 0u))) { discard; }
    return m;
}
/// Un seuil par point, bien mêlé à ses voisins : ce qui est transparent n'arrête qu'une part de la lumière, le carré de son opacité dans EEVEE (mesuré)
fn grain(p: vec2u) -> f32 {
    var t = array<f32, 16>(0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
    return (t[(p.y & 3u) * 4u + (p.x & 3u)] + 0.5) / 16.0;
}
@fragment fn ombre_trouee(s: Sort) {
    let x = opacite(s.uv); let seuil = bitcast<f32>(matiere.quoi.z);
    let a = select(x, step(seuil, x), seuil >= 0.0) * bitcast<f32>(places[s.rang].os.w);
    if (a * a < grain(vec2u(s.position.xy))) { discard; }
}

fn ecran(c: vec3f) -> vec3f { return select(1.055 * pow(max(c, vec3f(0.0)), vec3f(1.0 / 2.4)) - 0.055, c * 12.92, c <= vec3f(0.0031308)); }

/// Par combien cette lumière multiplie, à l'écran, la couleur d'un calque. Au-delà de 1 : de quoi la diviser, comme le mode « Densité couleur - ».
/// Le calque est d'un autre moteur, qui multiplie des couleurs d'écran ; sa couleur, rangée dans la matière, rend le compte juste
fn gain(lumiere: vec3f) -> vec3f {
    let c = max(matiere.prises[0].a.xyz, vec3f(0.001));
    let g = ecran(c * lumiere) / ecran(c);
    let vu = select(min(g, vec3f(1.0)), 1.0 - 1.0 / max(g, vec3f(1.0)), passe.rang.y == 2);
    return select(pow((vu + 0.055) / 1.055, vec3f(2.4)), vu / 12.92, vu <= vec3f(0.04045));
}

@fragment fn teinte(s: Sort, @builtin(front_facing) vers_nous: bool) -> Peint {
    let devant = vers_nous != (places[s.rang].os.z > 0u);
    let x = opacite(s.uv);
    let garde = dedans(s.p) & troue(x);
    var n = normalize(s.n);
    let v = normalize(vue.oeil.xyz - s.p * vue.oeil.w);
    if (!devant) { n = -n; }
    var c = matiere.couleur.rgb;
    var r = matiere.reste.x;
    var metal = matiere.reste.y;
    var e = matiere.emission.rgb;
    if (a(0u)) { c *= lit(i_couleur, 0u, s.uv).rgb; }
    if (a(1u)) { r *= nombre(lit(i_rugueux, 1u, s.uv), 1u); }
    if (a(2u)) { metal *= nombre(lit(i_metal, 2u, s.uv), 2u); }
    if (a(3u)) { n = bosses(n, s.p, s.uv); }
    if (a(4u)) { e *= lit(i_emission, 4u, s.uv).rgb; }
    if (garde == 0u || (matiere.quoi.y > 0u && !devant)) { discard; }
    let nv = clamp(dot(n, v), 0.001, 1.0);
    r = clamp(r, 0.0, 1.0); metal = clamp(metal, 0.0, 1.0);
    let ab = textureSampleLevel(table, borne, vec2f(nv, r) * (63.0 / 64.0) + 0.5 / 64.0, 0.0).rg;
    // comme EEVEE : entre le reflet et la normale, puis de l'image à la lumière moyenne quand la matière est très rugueuse
    let m2 = r * r; let net = 1.0 - m2;
    let dr = normalize(vue.tour * mix(n, reflect(-v, n), net * (sqrt(net) + m2)));
    let part = clamp(r / 0.7, 0.0, 1.0);
    let sh = clamp((r - 0.7) / 0.2, 0.0, 1.0);
    let reflet = mix(textureSampleLevel(ciel, tourne, place_ciel(dr), mix(part, sqrt(part), 0.4) * 4.0).rgb, diffus(dr), sh * sh) * vue.force.x;
    let recu = diffus(vue.tour * n) * vue.force.x;
    let face = matiere.reste.w;
    let f0 = mix(vec3f(face), c, metal);
    let f90 = select(1.0, 0.0, face <= 0.0 && metal == 0.0);
    // la lumière qui rebondit plusieurs fois dans la matière n'est pas perdue
    let un = f0 * ab.x + f90 * ab.y;
    let perdu = 1.0 - (ab.x + ab.y);
    let moyen = f0 + (f90 - f0) / 21.0;
    let brille = un + un * moyen * perdu / (1.0 - perdu * moyen);
    let mat = c * (1.0 - metal) * (1.0 - (face * ab.x + f90 * ab.y));
    var out = reflet * brille + recu * mat + e;
    for (var i = 0u; i < u32(vue.force.y); i++) {
        let q = lampes[i];
        var l = q.axe.xyz; var d = 1.0; var force = 1.0;
        if (q.place.w > 0.5) {
            l = q.place.xyz - s.p; d = length(l); l /= d;
            let b = d * d * q.droite.w; let k = clamp(1.0 - b * b, 0.0, 1.0);
            force = k * k / (d * d);
            if (q.place.w > 1.5) { force *= smoothstep(0.0, 1.0, dot(l, q.axe.xyz) * q.cone.x + q.cone.y) * step(0.0, dot(l, q.axe.xyz)); }
        }
        let nl = dot(n, l);
        if (nl <= 0.0 || force <= 0.0) { continue; }
        let large = q.axe.w / d;
        let vu = reflet_rond(n, v, l, large, nv, r) / (3.1415927 * large * large);
        out += q.couleur.rgb * force * eclaire(q, s.p, normalize(s.n) * select(-1.0, 1.0, devant), d) * (nl * mat / 3.1415927 + q.couleur.w * brille * vu);
    }
    if (passe.rang.y > 0) { out = gain(out); }
    let plein = select(x, 1.0, bitcast<f32>(matiere.quoi.z) >= 0.0) * bitcast<f32>(places[s.rang].os.w);
    return Peint(vec4f(out, 1.0) * plein, garde);
}
