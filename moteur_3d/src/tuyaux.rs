//! Les façons de dessiner un objet : plein, à moitié effacé, ou vu d'une lampe.
use wgpu::*;

pub const ECRAN: TextureFormat = TextureFormat::Rgba8UnormSrgb;
pub const FOND: TextureFormat = TextureFormat::Depth32Float;
pub const LISSE: u32 = 4;

pub struct Tuyaux {
    /// la scène, la matière, la passe, les ombres
    pub prises: [BindGroupLayout; 4],
    pub plein: RenderPipeline,
    pub voile: RenderPipeline,
    pub silhouette: RenderPipeline,
    pub ombre: RenderPipeline,
    pub ombre_trouee: RenderPipeline,
}

fn prise(n: u32, ty: BindingType) -> BindGroupLayoutEntry {
    BindGroupLayoutEntry { binding: n, visibility: ShaderStages::VERTEX_FRAGMENT, ty, count: None }
}

fn prises(c: &Device) -> [BindGroupLayout; 4] {
    let tampon = |ty, bouge| BindingType::Buffer { ty, has_dynamic_offset: bouge, min_binding_size: None };
    let (uni, lu) = (tampon(BufferBindingType::Uniform, false), tampon(BufferBindingType::Storage { read_only: true }, false));
    let img = BindingType::Texture { sample_type: TextureSampleType::Float { filterable: true }, view_dimension: TextureViewDimension::D2, multisampled: false };
    let sam = BindingType::Sampler(SamplerBindingType::Filtering);
    let prof = BindingType::Texture { sample_type: TextureSampleType::Depth, view_dimension: TextureViewDimension::D2Array, multisampled: false };
    let pl = |e: &[BindGroupLayoutEntry]| c.create_bind_group_layout(&BindGroupLayoutDescriptor { label: None, entries: e });
    [
        pl(&[prise(0, uni), prise(1, lu), prise(2, lu), prise(3, img), prise(4, img), prise(5, sam), prise(6, sam), prise(7, lu), prise(8, lu), prise(9, lu), prise(10, img)]),
        pl(&[prise(0, uni), prise(1, img), prise(2, img), prise(3, img), prise(4, img), prise(5, img), prise(6, img), prise(7, sam)]),
        pl(&[prise(0, tampon(BufferBindingType::Uniform, true))]),
        pl(&[prise(0, prof), prise(1, BindingType::Sampler(SamplerBindingType::Comparison))]),
    ]
}

/// Ce qui distingue une façon d'une autre
struct Facon {
    teinte: Option<&'static str>,
    couleur: Option<Option<BlendState>>,
    ecrit: bool,
    ecran: bool,
}

impl Tuyaux {
    pub fn monte(c: &Device, code: &str, point: u64) -> Self {
        let prises = prises(c);
        let m = c.create_shader_module(ShaderModuleDescriptor { label: None, source: ShaderSource::Wgsl(code.into()) });
        let tous: Vec<Option<&BindGroupLayout>> = prises.iter().map(Some).collect();
        let sols = [3, 4].map(|n| c.create_pipeline_layout(&PipelineLayoutDescriptor { label: None, bind_group_layouts: &tous[..n], immediate_size: 0 }));
        let attributs = vertex_attr_array![0 => Float32x3, 1 => Float32x3, 2 => Float32x2, 3 => Uint16x4, 4 => Unorm16x4];
        let fais = |f: Facon| {
            let cibles = [f.couleur.map(|blend| ColorTargetState { format: ECRAN, blend, write_mask: if f.teinte == Some("silhouette") { ColorWrites::empty() } else { ColorWrites::ALL } })];
            c.create_render_pipeline(&RenderPipelineDescriptor {
                label: None,
                layout: Some(&sols[usize::from(f.ecran)]),
                vertex: VertexState { module: &m, entry_point: Some("sommet"), compilation_options: Default::default(), buffers: &[VertexBufferLayout { array_stride: point, step_mode: VertexStepMode::Vertex, attributes: &attributs }] },
                primitive: Default::default(),
                depth_stencil: Some(DepthStencilState { format: FOND, depth_write_enabled: Some(f.ecrit), depth_compare: Some(CompareFunction::LessEqual), stencil: Default::default(), bias: DepthBiasState { constant: 0, slope_scale: if f.ecran { 0.0 } else { 1.5 }, clamp: 0.0 } }),
                multisample: MultisampleState { count: if f.ecran { LISSE } else { 1 }, ..Default::default() },
                fragment: f.teinte.map(|t| FragmentState { module: &m, entry_point: Some(t), compilation_options: Default::default(), targets: if f.ecran { &cibles } else { &[] } }),
                multiview_mask: None,
                cache: None,
            })
        };
        let plein = fais(Facon { teinte: Some("teinte"), couleur: Some(None), ecrit: true, ecran: true });
        let voile = fais(Facon { teinte: Some("teinte"), couleur: Some(Some(BlendState::PREMULTIPLIED_ALPHA_BLENDING)), ecrit: false, ecran: true });
        let silhouette = fais(Facon { teinte: Some("silhouette"), couleur: Some(None), ecrit: true, ecran: true });
        let ombre = fais(Facon { teinte: None, couleur: None, ecrit: true, ecran: false });
        let ombre_trouee = fais(Facon { teinte: Some("ombre_trouee"), couleur: None, ecrit: true, ecran: false });
        Self { prises, plein, voile, silhouette, ombre, ombre_trouee }
    }
}
