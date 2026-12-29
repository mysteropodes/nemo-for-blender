// Les flous, ombres et lueurs d'une forme : sa silhouette, mesurée au bord comme le fait le kit, puis adoucie par une cloche.
// Chaque halo a sa case dans une seule grande image ; il est calculé dans le repère de son calque.

struct Case {
    coin: vec2<u32>,        // sa place dans la grande image
    taille: vec2<u32>,
    origine: vec2<f32>,     // le centre de son premier point, dans le calque
    pas: f32,               // un point de la case, en unités du calque
    rayon: f32,
    couleur: vec4<f32>,     // telle qu'à l'écran
    debut: u32,             // ses côtés
    nombre: u32,
    genre: u32,             // 1 flou ou ombre, 2 lueur, 3 bord progressif
    regle: u32,             // 1 : pair-impair
    cloche: f32,            // l'écart de la cloche, en points de la case
    large: u32,             // largeur de la grande image
    vide: vec2<u32>,
}

struct Cote {
    bouts: vec4<f32>,
    larges: vec2<f32>,      // la largeur de son bord progressif, à chaque bout
    vide: vec2<f32>,
}

const LISERE = 0.012;

@group(0) @binding(0) var<uniform> c: Case;
@group(0) @binding(1) var<storage, read> cotes: array<Cote>;
@group(0) @binding(2) var<storage, read_write> un: array<f32>;
@group(0) @binding(3) var<storage, read_write> deux: array<f32>;
@group(0) @binding(4) var sortie: texture_storage_2d<rgba8unorm, write>;

fn lisse(v: f32) -> f32 {
    let x = clamp(v, 0.0, 1.0);
    return x * x * (3.0 - 2.0 * x);
}

fn ou(p: vec2<u32>) -> u32 {
    return (c.coin.y + p.y) * c.large + c.coin.x + p.x;
}

@compute @workgroup_size(8, 8)
fn silhouette(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= c.taille) { return; }
    let p = c.origine + vec2<f32>(id.xy) * c.pas;
    var loin = 1e30;
    var tours = 0;
    var large = 0.0;
    for (var i = c.debut; i < c.debut + c.nombre; i += 1u) {
        let s = cotes[i].bouts;
        let d = s.zw - s.xy;
        let v = p - s.xy;
        let t = clamp(dot(v, d) / max(dot(d, d), 1e-20), 0.0, 1.0);
        let e = v - d * t;
        if dot(e, e) < loin {
            loin = dot(e, e);
            large = mix(cotes[i].larges.x, cotes[i].larges.y, t);
        }
        let bas = s.y <= p.y;
        if bas != (s.w <= p.y) {                // ce côté coupe la ligne du point
            let cote = d.x * v.y - v.x * d.y;
            if bas && cote > 0.0 { tours += 1; }
            if !bas && cote < 0.0 { tours -= 1; }
        }
    }
    let dedans = select(tours != 0, (tours & 1) != 0, c.regle == 1u);
    let d = sqrt(loin);
    var v: f32;
    if c.genre == 2u {
        v = select(pow(lisse(1.0 - d / c.rayon), 2.6), 1.0, dedans);
    } else if c.genre == 3u {                   // plus de zéro : vers l'extérieur
        let a = c.rayon + max(large, 0.0) + LISERE;
        let b = c.rayon + max(-large, 0.0) + LISERE;
        v = lisse((select(-d, d, dedans) + a) / (a + b));
    } else {
        v = clamp(select(-d, d, dedans) / c.pas + 0.5, 0.0, 1.0);
    }
    un[ou(id.xy)] = v;
}

fn poids(i: i32) -> f32 {
    if c.cloche <= 0.0 { return 1.0; }
    let x = f32(i) / c.cloche;
    return exp(-0.5 * x * x);
}

@compute @workgroup_size(8, 8)
fn en_largeur(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= c.taille) { return; }
    let n = i32(ceil(c.cloche * 3.5));
    var s = 0.0;
    var t = 0.0;
    for (var i = -n; i <= n; i += 1) {
        let x = i32(id.x) + i;
        let k = poids(i);
        t += k;
        if x >= 0 && x < i32(c.taille.x) { s += k * un[ou(vec2(u32(x), id.y))]; }
    }
    deux[ou(id.xy)] = s / t;
}

@compute @workgroup_size(8, 8)
fn en_hauteur(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= c.taille) { return; }
    let n = i32(ceil(c.cloche * 3.5));
    var s = 0.0;
    var t = 0.0;
    for (var i = -n; i <= n; i += 1) {
        let y = i32(id.y) + i;
        let k = poids(i);
        t += k;
        if y >= 0 && y < i32(c.taille.y) { s += k * deux[ou(vec2(id.x, u32(y)))]; }
    }
    textureStore(sortie, vec2<i32>(c.coin + id.xy), vec4(c.couleur.rgb, s / t));
}
