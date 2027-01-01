// Un modèle : ses os, sa matière (métal et rugosité), la lumière de l'ambiance, et un soleil avec son ombre.
struct Vue {
    projection: mat4x4f, oeil: vec4f, tour: mat3x3f, sh: array<vec4f, 4>,
    soleil: vec4f, couleur_soleil: vec4f, ombre: mat4x4f, force: vec4f,
}
struct Place { matrice: mat4x4f, normale: mat3x3f, os: vec4u }
struct Matiere { couleur: vec4f, emission: vec4f, rugueux: f32, metal: f32, relief: f32, images: u32 }

@group(0) @binding(0) var<uniform> vue: Vue;
@group(0) @binding(1) var<storage, read> places: array<Place>;
@group(0) @binding(2) var<storage, read> os: array<mat4x4f>;
@group(0) @binding(3) var ciel: texture_2d<f32>;
@group(0) @binding(4) var table: texture_2d<f32>;
@group(0) @binding(5) var tourne: sampler;
@group(0) @binding(6) var borne: sampler;
@group(1) @binding(0) var<uniform> matiere: Matiere;
@group(1) @binding(1) var i_couleur: texture_2d<f32>;
@group(1) @binding(2) var i_rugueux: texture_2d<f32>;
@group(1) @binding(3) var i_relief: texture_2d<f32>;
@group(1) @binding(4) var i_emission: texture_2d<f32>;
@group(1) @binding(5) var repete: sampler;
@group(2) @binding(0) var ombre: texture_depth_2d;
@group(2) @binding(1) var compare: sampler_comparison;

struct Point { @location(0) p: vec3f, @location(1) n: vec3f, @location(2) uv: vec2f, @location(3) qui: vec4u, @location(4) poids: vec4f }
struct Sort { @builtin(position) position: vec4f, @location(0) p: vec3f, @location(1) n: vec3f, @location(2) uv: vec2f }

fn pose(v: Point, rang: u32) -> Sort {
    let l = places[rang];
    var p = vec4f(v.p, 1.0);
    var n = v.n;
    if (l.os.y > 0u) {
        let b = l.os.x;
        let m = os[b + v.qui.x] * v.poids.x + os[b + v.qui.y] * v.poids.y + os[b + v.qui.z] * v.poids.z + os[b + v.qui.w] * v.poids.w;
        p = m * p;
        n = (m * vec4f(n, 0.0)).xyz;
    }
    let q = l.matrice * p;
    return Sort(q, q.xyz, l.normale * n, v.uv);
}
// Blender compte la profondeur de -1 à 1, la carte de 0 à 1
fn borner(p: vec4f) -> vec4f { return vec4f(p.xy, (p.z + p.w) * 0.5, p.w); }

@vertex fn sommet(v: Point, @builtin(instance_index) rang: u32) -> Sort {
    var s = pose(v, rang);
    s.position = borner(vue.projection * vec4f(s.p, 1.0));
    return s;
}
@vertex fn sommet_ombre(v: Point, @builtin(instance_index) rang: u32) -> @builtin(position) vec4f {
    return borner(vue.ombre * vec4f(pose(v, rang).p, 1.0));
}

fn place_ciel(d: vec3f) -> vec2f {
    return vec2f(0.5 - atan2(d.y, d.x) / 6.2831853, 0.5 - asin(clamp(d.z, -1.0, 1.0)) / 3.1415927);
}
fn diffus(n: vec3f) -> vec3f { return max(vue.sh[0].rgb + vue.sh[1].rgb * n.y + vue.sh[2].rgb * n.z + vue.sh[3].rgb * n.x, vec3f(0.0)); }
fn bosses(n: vec3f, p: vec3f, uv: vec2f) -> vec3f {
    let dp1 = dpdx(p); let dp2 = dpdy(p); let du1 = dpdx(uv); let du2 = dpdy(uv);
    let t = cross(dp2, n) * du1.x + cross(n, dp1) * du2.x;
    let b = cross(dp2, n) * du1.y + cross(n, dp1) * du2.y;
    let k = inverseSqrt(max(max(dot(t, t), dot(b, b)), 1e-20));
    var m = textureSample(i_relief, repete, uv).xyz * 2.0 - 1.0;
    m = vec3f(-m.x * matiere.relief, m.y * matiere.relief, m.z);    // l’écran et nos images se lisent de haut en bas
    return normalize(t * k * m.x + b * k * m.y + n * m.z);
}
fn eclaire(p: vec3f, n: vec3f) -> f32 {
    let q = vue.ombre * vec4f(p + n * vue.soleil.w, 1.0);
    let uv = vec2f(q.x, -q.y) / q.w * 0.5 + 0.5;
    if (any(uv < vec2f(0.0)) || any(uv > vec2f(1.0))) { return 1.0; }
    let z = (q.z / q.w + 1.0) * 0.5 - 0.0005;
    let pas = vue.couleur_soleil.w;
    var c = 0.0;
    for (var i = -2; i <= 2; i++) { for (var j = -2; j <= 2; j++) { c += textureSampleCompareLevel(ombre, compare, uv + vec2f(f32(i), f32(j)) * pas, z); } }
    return c / 25.0;
}

@fragment fn teinte(s: Sort, @builtin(front_facing) devant: bool) -> @location(0) vec4f {
    var n = normalize(s.n);
    let v = normalize(vue.oeil.xyz - s.p * vue.oeil.w);
    if (dot(n, v) < 0.0 && !devant) { n = -n; }
    var c = matiere.couleur;
    var r = matiere.rugueux;
    var metal = matiere.metal;
    var e = matiere.emission.rgb;
    if ((matiere.images & 1u) != 0u) { let t = textureSample(i_couleur, repete, s.uv); c *= t; }
    if ((matiere.images & 2u) != 0u) { let t = textureSample(i_rugueux, repete, s.uv); r *= t.g; metal *= t.b; }
    if ((matiere.images & 4u) != 0u) { n = bosses(n, s.p, s.uv); }
    if ((matiere.images & 8u) != 0u) { e *= textureSample(i_emission, repete, s.uv).rgb; }
    let nv = clamp(dot(n, v), 0.001, 1.0);
    r = clamp(r, 0.0, 1.0);
    let ab = textureSampleLevel(table, borne, vec2f(nv, r) * (63.0 / 64.0) + 0.5 / 64.0, 0.0).rg;
    // comme EEVEE : entre le reflet et la normale, puis de l'image à la lumière moyenne quand la matière est très rugueuse
    let m2 = r * r; let net = 1.0 - m2;
    let dr = normalize(vue.tour * mix(n, reflect(-v, n), net * (sqrt(net) + m2)));
    let part = clamp(r / 0.7, 0.0, 1.0);
    let sh = clamp((r - 0.7) / 0.2, 0.0, 1.0);
    let reflet = mix(textureSampleLevel(ciel, tourne, place_ciel(dr), mix(part, sqrt(part), 0.4) * 4.0).rgb, diffus(dr), sh * sh) * vue.force.x;
    let recu = diffus(vue.tour * n) * vue.force.x;
    let f0 = mix(vec3f(0.04), c.rgb, metal);
    // la lumière qui rebondit plusieurs fois dans la matière n'est pas perdue
    let un = f0 * ab.x + ab.y;
    let perdu = 1.0 - (ab.x + ab.y);
    let moyen = f0 + (1.0 - f0) / 21.0;
    let brille = un + un * moyen * perdu / (1.0 - perdu * moyen);
    let mat = c.rgb * (1.0 - metal) * (1.0 - (0.04 * ab.x + ab.y));
    var out = reflet * brille + recu * mat + e;
    if (vue.force.y > 0.0) {
        let l = vue.soleil.xyz; let nl = dot(n, l);
        if (nl > 0.0) {
            let h = normalize(l + v); let nh = max(dot(n, h), 0.0); let a = clamp(r * r + vue.force.z * 0.5, 0.002, 1.0); let a2 = a * a;
            let q = nh * nh * (a2 - 1.0) + 1.0;
            let g = 0.5 / (nl * sqrt(nv * nv * (1.0 - a2) + a2) + nv * sqrt(nl * nl * (1.0 - a2) + a2));
            let f = f0 + (1.0 - f0) * pow(1.0 - max(dot(v, h), 0.0), 5.0);
            out += vue.couleur_soleil.rgb * nl * eclaire(s.p, n) * (mat / 3.1415927 + f * a2 / (3.1415927 * q * q) * g);
        }
    }
    return vec4f(out, 1.0);
}
