// Rassemble les quatre quarts de chaque point. Un quart que la forme ne touche pas (opacité négative) ne compte pas.

@group(0) @binding(0) var quarts: texture_multisampled_2d<f32>;

@vertex
fn partout(@builtin(vertex_index) n: u32) -> @builtin(position) vec4<f32> {
    return vec4(f32((n << 1u) & 2u) * 2.0 - 1.0, f32(n & 2u) * 2.0 - 1.0, 0.0, 1.0);
}

@fragment
fn rassemble(@builtin(position) p: vec4<f32>) -> @location(0) vec4<f32> {
    var s = vec4(0.0);
    var n = 0.0;
    for (var k = 0; k < 4; k += 1) {
        let c = textureLoad(quarts, vec2<i32>(p.xy), k);
        if c.a >= 0.0 { s += c; n += 1.0; }
    }
    return select(vec4(0.0, 0.0, 0.0, -1.0), s / max(n, 1.0), n > 0.0);
}
