//! Le flou de mouvement : plusieurs instants dessinés l'un après l'autre, dont la carte fait la moyenne.

use vello::wgpu;

pub struct Cumul {
    ajoute: wgpu::ComputePipeline,
    rend: wgpu::ComputePipeline,
    reglage: wgpu::Buffer,
    commun: wgpu::BindGroup,
    image: wgpu::BindGroup,
    sortie: wgpu::BindGroup,
    taille: [u32; 2],
}

impl Cumul {
    /// `vue` : l'image que dessine le moteur ; la moyenne y revient à la fin
    pub fn nouveau(carte: &wgpu::Device, vue: &wgpu::TextureView, largeur: u32, hauteur: u32) -> Self {
        let place = |ty| wgpu::BindGroupLayoutEntry { binding: 0, visibility: wgpu::ShaderStages::COMPUTE, ty, count: None };
        let tampon = |ty| wgpu::BindingType::Buffer { ty, has_dynamic_offset: false, min_binding_size: None };
        let dit = |entrees: &[wgpu::BindGroupLayoutEntry]| carte.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor { label: Some("nemo-2d-cumul"), entries: entrees });
        let commun = dit(&[place(tampon(wgpu::BufferBindingType::Uniform)), wgpu::BindGroupLayoutEntry { binding: 1, ..place(tampon(wgpu::BufferBindingType::Storage { read_only: false })) }]);
        let lue = dit(&[place(wgpu::BindingType::Texture { sample_type: wgpu::TextureSampleType::Float { filterable: false }, view_dimension: wgpu::TextureViewDimension::D2, multisampled: false })]);
        let ecrite = dit(&[place(wgpu::BindingType::StorageTexture { access: wgpu::StorageTextureAccess::WriteOnly, format: wgpu::TextureFormat::Rgba8Unorm, view_dimension: wgpu::TextureViewDimension::D2 })]);
        let texte = carte.create_shader_module(wgpu::ShaderModuleDescriptor { label: Some("cumul.wgsl"), source: wgpu::ShaderSource::Wgsl(include_str!("cumul.wgsl").into()) });
        let passe = |nom, autre: &wgpu::BindGroupLayout| {
            let plan = carte.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor { label: None, bind_group_layouts: &[Some(&commun), Some(autre)], immediate_size: 0 });
            carte.create_compute_pipeline(&wgpu::ComputePipelineDescriptor { label: Some(nom), layout: Some(&plan), module: &texte, entry_point: Some(nom), compilation_options: Default::default(), cache: None })
        };
        let (ajoute, rend) = (passe("ajoute", &lue), passe("rend", &ecrite));
        let garde = |taille, usage| carte.create_buffer(&wgpu::BufferDescriptor { label: Some("cumul"), size: taille, usage, mapped_at_creation: false });
        let reglage = garde(16, wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST);
        let somme = garde(u64::from(largeur) * u64::from(hauteur) * 16, wgpu::BufferUsages::STORAGE);
        let lie = |forme, entrees: &[wgpu::BindGroupEntry]| carte.create_bind_group(&wgpu::BindGroupDescriptor { label: None, layout: forme, entries: entrees });
        let vue = [wgpu::BindGroupEntry { binding: 0, resource: wgpu::BindingResource::TextureView(vue) }];
        let commun = lie(&commun, &[wgpu::BindGroupEntry { binding: 0, resource: reglage.as_entire_binding() }, wgpu::BindGroupEntry { binding: 1, resource: somme.as_entire_binding() }]);
        Self { ajoute, rend, reglage, commun, image: lie(&lue, &vue), sortie: lie(&ecrite, &vue), taille: [largeur, hauteur] }
    }

    fn passe(&self, carte: &wgpu::Device, file: &wgpu::Queue, quoi: &wgpu::ComputePipeline, image: &wgpu::BindGroup) {
        let mut ordres = carte.create_command_encoder(&Default::default());
        {
            let mut p = ordres.begin_compute_pass(&Default::default());
            p.set_pipeline(quoi);
            p.set_bind_group(0, &self.commun, &[]);
            p.set_bind_group(1, image, &[]);
            p.dispatch_workgroups(self.taille[0].div_ceil(8), self.taille[1].div_ceil(8), 1);
        }
        file.submit(Some(ordres.finish()));
    }

    pub fn ajoute(&self, carte: &wgpu::Device, file: &wgpu::Queue, poids: f32, neuf: bool) {
        let mut r = [0u8; 16];
        for (q, v) in r.chunks_exact_mut(4).zip([self.taille[0], self.taille[1], poids.to_bits(), neuf.into()]) {
            q.copy_from_slice(&v.to_ne_bytes());
        }
        file.write_buffer(&self.reglage, 0, &r);
        self.passe(carte, file, &self.ajoute, &self.image);
    }

    pub fn rend(&self, carte: &wgpu::Device, file: &wgpu::Queue) {
        self.passe(carte, file, &self.rend, &self.sortie);
    }
}
