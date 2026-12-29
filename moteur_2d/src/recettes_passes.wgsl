// Ce qu'on fait d'une matière calculée : boucher son tour, la réduire de moitié, la rendre au moteur.

@group(0) @binding(0) var avant: texture_2d<f32>;

@vertex
fn partout(@builtin(vertex_index) n: u32) -> @builtin(position) vec4<f32> {
    return vec4(f32((n << 1u) & 2u) * 2.0 - 1.0, f32(n & 2u) * 2.0 - 1.0, 0.0, 1.0);
}

/// Un point que la forme ne touche pas (opacité négative) prend la valeur de ses voisins : le bord de la forme se lit juste
@fragment
fn bouche(@builtin(position) p: vec4<f32>) -> @location(0) vec4<f32> {
    let i = vec2<i32>(p.xy);
    let c = textureLoad(avant, i, 0);
    if c.a >= 0.0 { return c; }
    let fin = vec2<i32>(textureDimensions(avant)) - 1;
    var s = vec4(0.0);
    var n = 0.0;
    for (var k = 0; k < 9; k += 1) {
        let v = textureLoad(avant, clamp(i + vec2(k % 3, k / 3) - 1, vec2(0), fin), 0);
        if v.a >= 0.0 { s += v; n += 1.0; }
    }
    return select(c, s / max(n, 1.0), n > 0.0);
}

@fragment
fn moitie(@builtin(position) p: vec4<f32>) -> @location(0) vec4<f32> {
    let i = vec2<i32>(p.xy) * 2;
    let fin = vec2<i32>(textureDimensions(avant)) - 1;
    var s = vec4(0.0);
    for (var k = 0; k < 4; k += 1) {
        s += max(textureLoad(avant, min(i + vec2(k % 2, k / 2), fin), 0), vec4(0.0));
    }
    return s / 4.0;
}

@fragment
fn code(@builtin(position) p: vec4<f32>) -> @location(0) vec4<f32> {
    let c = max(textureLoad(avant, vec2<i32>(p.xy), 0), vec4(0.0));
    return vec4(select(1.055 * pow(max(c.rgb, vec3(1e-9)), vec3(1.0 / 2.4)) - 0.055, c.rgb * 12.92, c.rgb <= vec3(0.0031308)), c.a);
}
