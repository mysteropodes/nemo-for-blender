// Le flou de mouvement : la moyenne, en lumière linéaire, de plusieurs instants de la même image.

struct Reglage {
    taille: vec2<u32>,
    poids: f32,
    neuf: u32,              // 1 : le premier instant efface ce qui restait
}

@group(0) @binding(0) var<uniform> r: Reglage;
@group(0) @binding(1) var<storage, read_write> cumul: array<vec4<f32>>;
@group(1) @binding(0) var image: texture_2d<f32>;
@group(1) @binding(0) var sortie: texture_storage_2d<rgba8unorm, write>;

fn dec(c: vec3<f32>) -> vec3<f32> {
    return select(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, c <= vec3(0.04045));
}

fn enc(c: vec3<f32>) -> vec3<f32> {
    return select(1.055 * pow(max(c, vec3(1e-9)), vec3(1.0 / 2.4)) - 0.055, c * 12.92, c <= vec3(0.0031308));
}

@compute @workgroup_size(8, 8)
fn ajoute(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= r.taille) { return; }
    let i = id.y * r.taille.x + id.x;
    let c = textureLoad(image, vec2<i32>(id.xy), 0);
    let avant = select(cumul[i], vec4(0.0), r.neuf == 1u);
    cumul[i] = avant + r.poids * vec4(dec(c.rgb) * c.a, c.a);
}

@compute @workgroup_size(8, 8)
fn rend(@builtin(global_invocation_id) id: vec3<u32>) {
    if any(id.xy >= r.taille) { return; }
    let c = cumul[id.y * r.taille.x + id.x];
    textureStore(sortie, vec2<i32>(id.xy), vec4(enc(c.rgb / max(c.a, 1e-6)), c.a));
}
