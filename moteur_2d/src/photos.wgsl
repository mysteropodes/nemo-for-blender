// Le flou d'une photo : une cloche en largeur puis en hauteur, en lumière linéaire, sur des couleurs multipliées par leur opacité.

struct Reglage {
    sortie: vec2<u32>,
    source: vec2<u32>,
    marge: u32,             // ce qui dépasse de l'image de chaque côté
    cloche: f32,            // l'écart, en points de la source
    tendu: u32,             // 1 : les bords se prolongent ; 0 : rien au-dehors
    vide: u32,
}

@group(0) @binding(0) var<uniform> r: Reglage;
@group(0) @binding(1) var source: texture_2d<f32>;
@group(0) @binding(2) var<storage, read_write> entre: array<vec4<f32>>;
@group(0) @binding(3) var sortie: texture_storage_2d<rgba8unorm, write>;

fn dec(c: vec3<f32>) -> vec3<f32> {
    return select(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, c <= vec3(0.04045));
}

fn enc(c: vec3<f32>) -> vec3<f32> {
    return select(1.055 * pow(max(c, vec3(1e-9)), vec3(1.0 / 2.4)) - 0.055, c * 12.92, c <= vec3(0.0031308));
}

fn poids(i: i32) -> f32 {
    if r.cloche <= 0.0 { return 1.0; }
    let x = f32(i) / r.cloche;
    return exp(-0.5 * x * x);
}

/// Le point à lire et s'il compte
fn borne(v: i32, n: u32) -> vec2<i32> {
    let b = clamp(v, 0, i32(n) - 1);
    return vec2(b, select(0, 1, b == v || r.tendu == 1u));
}

@compute @workgroup_size(8, 8)
fn en_largeur(@builtin(global_invocation_id) id: vec3<u32>) {
    if id.x >= r.sortie.x || id.y >= r.source.y { return; }
    let n = i32(ceil(r.cloche * 3.5));
    var s = vec4(0.0);
    var t = 0.0;
    for (var i = -n; i <= n; i += 1) {
        let k = poids(i);
        t += k;
        let x = borne(i32(id.x) - i32(r.marge) + i, r.source.x);
        if x.y == 1 {
            let c = textureLoad(source, vec2(x.x, i32(id.y)), 0);
            s += k * vec4(dec(c.rgb), c.a);
        }
    }
    entre[id.y * r.sortie.x + id.x] = s / t;
}

@compute @workgroup_size(8, 8)
fn en_hauteur(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= r.sortie) { return; }
    let n = i32(ceil(r.cloche * 3.5));
    var s = vec4(0.0);
    var t = 0.0;
    for (var i = -n; i <= n; i += 1) {
        let k = poids(i);
        t += k;
        let y = borne(i32(id.y) - i32(r.marge) + i, r.source.y);
        if y.y == 1 { s += k * entre[u32(y.x) * r.sortie.x + id.x]; }
    }
    s /= t;
    textureStore(sortie, vec2<i32>(id.xy), vec4(enc(s.rgb), s.a));
}
