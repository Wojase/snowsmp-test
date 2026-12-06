//! Liczenie i weryfikacja sum kontrolnych (SHA-1, SHA-256, SHA-512).

use sha1::Sha1;
use sha2::{Digest, Sha256, Sha512};
use std::fs::File;
use std::io::{self, Read};
use std::path::Path;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Algo {
    Sha1,
    Sha256,
    Sha512,
}

impl Algo {
    pub fn hex_len(self) -> usize {
        match self {
            Algo::Sha1 => 40,
            Algo::Sha256 => 64,
            Algo::Sha512 => 128,
        }
    }
}

/// Licznik sumy, do którego można dopisywać kolejne kawałki (np. przy pobieraniu strumieniowym).
pub enum Hasher {
    Sha1(Sha1),
    Sha256(Sha256),
    Sha512(Sha512),
}

impl Hasher {
    pub fn new(algo: Algo) -> Self {
        match algo {
            Algo::Sha1 => Hasher::Sha1(Sha1::new()),
            Algo::Sha256 => Hasher::Sha256(Sha256::new()),
            Algo::Sha512 => Hasher::Sha512(Sha512::new()),
        }
    }

    pub fn update(&mut self, data: &[u8]) {
        match self {
            Hasher::Sha1(h) => h.update(data),
            Hasher::Sha256(h) => h.update(data),
            Hasher::Sha512(h) => h.update(data),
        }
    }

    pub fn finish_hex(self) -> String {
        match self {
            Hasher::Sha1(h) => hex::encode(h.finalize()),
            Hasher::Sha256(h) => hex::encode(h.finalize()),
            Hasher::Sha512(h) => hex::encode(h.finalize()),
        }
    }
}

pub fn hash_bytes(algo: Algo, data: &[u8]) -> String {
    let mut h = Hasher::new(algo);
    h.update(data);
    h.finish_hex()
}

pub fn hash_file(algo: Algo, path: &Path) -> io::Result<String> {
    let mut f = File::open(path)?;
    let mut h = Hasher::new(algo);
    let mut buf = vec![0u8; 256 * 1024];
    loop {
        let n = f.read(&mut buf)?;
        if n == 0 {
            break;
        }
        h.update(&buf[..n]);
    }
    Ok(h.finish_hex())
}

/// Porównuje dwie sumy w zapisie szesnastkowym (bez względu na wielkość liter).
pub fn same_hash(a: &str, b: &str) -> bool {
    a.trim().eq_ignore_ascii_case(b.trim())
}

/// `true`, jeśli plik istnieje i ma oczekiwaną sumę. Brak pliku to `false`, nie błąd.
pub fn verify_file(path: &Path, algo: Algo, expected: &str) -> io::Result<bool> {
    if !path.is_file() {
        return Ok(false);
    }
    Ok(same_hash(&hash_file(algo, path)?, expected))
}

/// Czy napis wygląda jak poprawna suma danego typu.
pub fn is_valid_hex(algo: Algo, s: &str) -> bool {
    s.len() == algo.hex_len() && s.chars().all(|c| c.is_ascii_hexdigit())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;

    const ABC_SHA1: &str = "a9993e364706816aba3e25717850c26c9cd0d89d";
    const ABC_SHA256: &str = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
    const ABC_SHA512: &str = "ddaf35a193617abacc417349ae20413112e6fa4e89a97ea20a9eeee64b55d39a2192992a274fc1a836ba3c23a3feebbd454d4423643ce80e2a9ac94fa54ca49f";

    #[test]
    fn znane_wektory() {
        assert_eq!(hash_bytes(Algo::Sha1, b"abc"), ABC_SHA1);
        assert_eq!(hash_bytes(Algo::Sha256, b"abc"), ABC_SHA256);
        assert_eq!(hash_bytes(Algo::Sha512, b"abc"), ABC_SHA512);
    }

    #[test]
    fn hasher_strumieniowy_daje_ten_sam_wynik() {
        let mut h = Hasher::new(Algo::Sha512);
        h.update(b"a");
        h.update(b"bc");
        assert_eq!(h.finish_hex(), ABC_SHA512);
    }

    #[test]
    fn weryfikacja_pliku() {
        let dir = tempfile::tempdir().unwrap();
        let p = dir.path().join("mod.jar");
        File::create(&p).unwrap().write_all(b"abc").unwrap();
        assert!(verify_file(&p, Algo::Sha512, ABC_SHA512).unwrap());
        assert!(verify_file(&p, Algo::Sha512, &ABC_SHA512.to_uppercase()).unwrap());
        assert!(verify_file(&p, Algo::Sha1, ABC_SHA1).unwrap());
        // zmieniona zawartość -> niezgodność
        File::create(&p).unwrap().write_all(b"abd").unwrap();
        assert!(!verify_file(&p, Algo::Sha512, ABC_SHA512).unwrap());
    }

    #[test]
    fn brak_pliku_to_niezgodnosc_a_nie_blad() {
        let dir = tempfile::tempdir().unwrap();
        assert!(!verify_file(&dir.path().join("nie-ma.jar"), Algo::Sha512, ABC_SHA512).unwrap());
    }

    #[test]
    fn poprawnosc_zapisu_sumy() {
        assert!(is_valid_hex(Algo::Sha512, ABC_SHA512));
        assert!(!is_valid_hex(Algo::Sha512, ABC_SHA1));
        assert!(!is_valid_hex(Algo::Sha1, "z9993e364706816aba3e25717850c26c9cd0d89d"));
    }
}
