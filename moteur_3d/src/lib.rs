//! Essai d'un moteur 3D pour l'aperçu, appelé par `ctypes` depuis Blender.
mod carte;
mod ciel;
mod moteur;

use moteur::{Moteur, Objet, POINT};
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::slice::{from_raw_parts as lis, from_raw_parts_mut};

fn garde(f: impl FnOnce() -> Result<(), String>) -> i32 {
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(Ok(())) => 0,
        Ok(Err(e)) => {
            eprintln!("nemo 3D : {e}");
            1
        }
        Err(_) => 2,
    }
}

#[no_mangle]
pub extern "C" fn nm3_ouvre(l: u32, h: u32) -> *mut Moteur {
    let mut m = std::ptr::null_mut();
    garde(|| {
        let q = Moteur::ouvre(l, h)?;
        eprintln!("nemo 3D : {}", q.carte());
        m = Box::into_raw(Box::new(q));
        Ok(())
    });
    m
}

/// # Safety
/// `m` vient de `nm3_ouvre`, et ne sert plus ensuite.
#[no_mangle]
pub unsafe extern "C" fn nm3_ferme(m: *mut Moteur) {
    drop(Box::from_raw(m));
}

/// # Safety
/// Les tableaux ont les tailles dites.
#[no_mangle]
pub unsafe extern "C" fn nm3_maille(m: *mut Moteur, n: u32, points: u32, p: *const u8, faces: u32, f: *const u32) -> i32 {
    garde(|| {
        (*m).maille(n, lis(p, points as usize * POINT as usize), lis(f, faces as usize));
        Ok(())
    })
}

/// # Safety
/// `p` : 4 octets par point.
#[no_mangle]
pub unsafe extern "C" fn nm3_image(m: *mut Moteur, n: u32, l: u32, h: u32, p: *const u8, vraie: u32) -> i32 {
    garde(|| {
        (*m).image(n, l, h, lis(p, l as usize * h as usize * 4), vraie != 0);
        Ok(())
    })
}

/// # Safety
/// `nombres` : 11, `images` : 4.
#[no_mangle]
pub unsafe extern "C" fn nm3_matiere(m: *mut Moteur, n: u32, nombres: *const [f32; 11], images: *const [u32; 4]) -> i32 {
    garde(|| {
        (*m).matiere(n, &*nombres, &*images);
        Ok(())
    })
}

/// # Safety
/// `p` : 4 nombres par point, de haut en bas.
#[no_mangle]
pub unsafe extern "C" fn nm3_ciel(m: *mut Moteur, l: u32, h: u32, p: *const f32) -> i32 {
    garde(|| {
        (*m).ciel(l, h, lis(p, l as usize * h as usize * 4));
        Ok(())
    })
}

/// # Safety
/// `vue` : 76 nombres ; `objets` et `quoi` : `n` ; `os` : 16 nombres chacun ; `sortie` : 4 octets par point.
#[no_mangle]
pub unsafe extern "C" fn nm3_dessine(m: *mut Moteur, vue: *const [f32; 76], fond: *const [f32; 4], n: u32, objets: *const Objet, quoi: *const [u32; 2], nos: u32, os: *const f32, sortie: *mut u8, octets: u64) -> i32 {
    garde(|| {
        let mut v = *vue;
        let n = n as usize;
        let os = if nos == 0 { &[][..] } else { lis(os, nos as usize * 16) };
        (*m).dessine(&mut v, *fond, lis(objets, n), lis(quoi, n), os, from_raw_parts_mut(sortie, octets as usize))
    })
}

/// Le soleil tiré de l'image d'ambiance : direction, largeur, couleur
/// # Safety
/// `sortie` : 8 nombres.
#[no_mangle]
pub unsafe extern "C" fn nm3_soleil(m: *mut Moteur, sortie: *mut [f32; 8]) {
    *sortie = (*m).soleil();
}
