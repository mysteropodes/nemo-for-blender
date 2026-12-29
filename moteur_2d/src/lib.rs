//! Le moteur 2D de l'essai, vu du C. L'interface est décrite dans CONTRAT.md ; `ctypes` l'appelle depuis Blender.
//! Rien ne traverse cette porte par une panique : elle devient un code et un message.

mod dessin;
mod halos;
mod peintures;
mod retour;

use dessin::{Calque, Moteur};
use peintures::Peinture;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::slice::from_raw_parts;
use std::sync::Mutex;
use vello::kurbo::Affine;

static MESSAGE: Mutex<String> = Mutex::new(String::new());

fn note(texte: String) {
    *MESSAGE.lock().unwrap_or_else(|e| e.into_inner()) = texte;
}

/// 0 réussi, 1 refusé avec un message, 2 panique
fn garde(f: impl FnOnce() -> Result<(), String>) -> i32 {
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(Ok(())) => 0,
        Ok(Err(e)) => {
            note(e);
            1
        }
        Err(p) => {
            let dit = p.downcast_ref::<String>().cloned();
            note(dit.or_else(|| p.downcast_ref::<&str>().map(|s| s.to_string())).unwrap_or_else(|| "le moteur s'est arrêté".into()));
            2
        }
    }
}

unsafe fn copie(texte: &str, tampon: *mut u8, taille: u32) -> u32 {
    if tampon.is_null() || taille == 0 {
        return 0;
    }
    let mut n = texte.len().min(taille as usize - 1);
    while !texte.is_char_boundary(n) {
        n -= 1;
    }
    std::ptr::copy_nonoverlapping(texte.as_ptr(), tampon, n);
    *tampon.add(n) = 0;
    n as u32
}

unsafe fn a_moi<'a>(m: *mut Moteur) -> Result<&'a mut Moteur, String> {
    m.as_mut().ok_or_else(|| "moteur fermé".to_string())
}

#[no_mangle]
pub extern "C" fn nm2_ouvre(largeur: u32, hauteur: u32) -> *mut Moteur {
    let mut rend = std::ptr::null_mut();
    garde(|| {
        rend = Box::into_raw(Box::new(Moteur::ouvre(largeur, hauteur)?));
        Ok(())
    });
    rend
}

/// # Safety
/// `tampon` tient `taille` octets.
#[no_mangle]
pub unsafe extern "C" fn nm2_erreur(tampon: *mut u8, taille: u32) -> u32 {
    let m = MESSAGE.lock().unwrap_or_else(|e| e.into_inner()).clone();
    copie(&m, tampon, taille)
}

/// # Safety
/// `m` vient de `nm2_ouvre` ; `tampon` tient `taille` octets.
#[no_mangle]
pub unsafe extern "C" fn nm2_carte(m: *mut Moteur, tampon: *mut u8, taille: u32) -> u32 {
    a_moi(m).map_or(0, |m| copie(&m.carte(), tampon, taille))
}

/// # Safety
/// `m` vient de `nm2_ouvre`.
#[no_mangle]
pub unsafe extern "C" fn nm2_fond(m: *mut Moteur, r: f32, v: f32, b: f32, a: f32) {
    if let Ok(m) = a_moi(m) {
        m.fond = [r, v, b, a];
    }
}

/// # Safety
/// `tailles` tient `contours` nombres, `points` deux fois leur somme.
#[no_mangle]
pub unsafe extern "C" fn nm2_forme(m: *mut Moteur, numero: u32, contours: u32, tailles: *const u32, points: *const f32, regle: u32) -> i32 {
    garde(|| {
        let m = a_moi(m)?;
        if tailles.is_null() || points.is_null() {
            return Err("forme sans points".into());
        }
        let tailles = from_raw_parts(tailles, contours as usize);
        let n: usize = tailles.iter().map(|t| *t as usize).sum();
        m.forme(numero, tailles, from_raw_parts(points, n * 2), regle)
    })
}

/// # Safety
/// `pixels` tient largeur × hauteur × 4 octets, `matrice` 6 nombres.
#[no_mangle]
pub unsafe extern "C" fn nm2_peinture(m: *mut Moteur, numero: u32, largeur: u32, hauteur: u32, pixels: *const u8, sorte: u32, matrice: *const f32) -> i32 {
    garde(|| {
        let m = a_moi(m)?;
        if pixels.is_null() || matrice.is_null() || numero == 0 {
            return Err("image sans pixels, sans place ou de numéro nul".into());
        }
        let place = Affine::new(std::array::from_fn(|i| f64::from(*matrice.add(i))));
        let pixels = from_raw_parts(pixels, largeur as usize * hauteur as usize * 4).to_vec();
        m.peinture(numero, Peinture::nouvelle(largeur, hauteur, pixels, sorte & 1 != 0, sorte & 2 != 0, place)?);
        Ok(())
    })
}

/// # Safety
/// `calques` tient `nombre` calques ; `sortie` largeur × hauteur × 4 octets, ou nul ; `temps` 4 nombres, ou nul.
#[no_mangle]
pub unsafe extern "C" fn nm2_image(m: *mut Moteur, nombre: u32, calques: *const Calque, sortie: *mut u8, temps: *mut f64) -> i32 {
    garde(|| {
        let m = a_moi(m)?;
        if calques.is_null() && nombre > 0 {
            return Err("calques absents".into());
        }
        let calques = if nombre == 0 { &[] } else { from_raw_parts(calques, nombre as usize) };
        let sortie = (!sortie.is_null()).then(|| std::slice::from_raw_parts_mut(sortie, m.octets()));
        let t = m.image(calques, sortie)?;
        if !temps.is_null() {
            std::ptr::copy_nonoverlapping(t.as_ptr(), temps, 4);
        }
        Ok(())
    })
}

/// # Safety
/// `m` vient de `nm2_ouvre` et ne sert plus ensuite.
#[no_mangle]
pub unsafe extern "C" fn nm2_ferme(m: *mut Moteur) {
    if !m.is_null() {
        garde(|| {
            drop(Box::from_raw(m));
            Ok(())
        });
    }
}
