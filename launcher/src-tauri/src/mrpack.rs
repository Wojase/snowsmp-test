//! Odczyt paczki w formacie Modrinth (.mrpack): `modrinth.index.json` + katalogi overrides.

use crate::hash::{is_valid_hex, Algo};
use anyhow::{anyhow, bail, Context, Result};
use serde::{Deserialize, Serialize};
use std::cmp::Ordering;
use std::collections::{BTreeMap, HashMap};
use std::io::{Cursor, Read};

#[derive(Debug, Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Index {
    pub format_version: u32,
    pub game: String,
    pub version_id: String,
    pub name: String,
    #[serde(default)]
    pub summary: Option<String>,
    pub files: Vec<PackFile>,
    pub dependencies: HashMap<String, String>,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PackFile {
    pub path: String,
    pub hashes: Hashes,
    #[serde(default)]
    pub env: Option<Env>,
    pub downloads: Vec<String>,
    #[serde(default)]
    pub file_size: Option<u64>,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct Hashes {
    #[serde(default)]
    pub sha1: Option<String>,
    #[serde(default)]
    pub sha512: Option<String>,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct Env {
    #[serde(default = "required")]
    pub client: String,
    #[serde(default = "required")]
    pub server: String,
}

fn required() -> String {
    "required".into()
}

impl PackFile {
    /// Plik jest potrzebny po stronie klienta, gdy env.client != "unsupported" (brak env = potrzebny).
    pub fn is_client(&self) -> bool {
        self.env.as_ref().map(|e| e.client != "unsupported").unwrap_or(true)
    }

    pub fn sha512(&self) -> &str {
        self.hashes.sha512.as_deref().unwrap_or_default()
    }
}

#[derive(Debug, Clone)]
pub struct Pack {
    pub index: Index,
    /// Pliki z `overrides/` nadpisane przez `client-overrides/` (ścieżka względna -> zawartość).
    pub overrides: BTreeMap<String, Vec<u8>>,
}

impl Pack {
    pub fn minecraft_version(&self) -> &str {
        &self.index.dependencies["minecraft"]
    }

    pub fn neoforge_version(&self) -> &str {
        &self.index.dependencies["neoforge"]
    }

    pub fn client_files(&self) -> Vec<&PackFile> {
        self.index.files.iter().filter(|f| f.is_client()).collect()
    }
}

/// Ścieżka wewnątrz instancji musi być względna i nie może wychodzić poza nią.
pub fn is_safe_relative_path(p: &str) -> bool {
    if p.is_empty() || p.starts_with('/') || p.starts_with('\\') || p.contains(':') || p.contains('\0') {
        return false;
    }
    p.split(['/', '\\']).all(|part| !part.is_empty() && part != ".." && part != ".")
}

const ALLOWED_HOSTS: &[&str] = &[
    "cdn.modrinth.com",
    "github.com",
    "raw.githubusercontent.com",
    "gitlab.com",
];

fn allowed_download(url: &str) -> bool {
    let Some(rest) = url.strip_prefix("https://") else {
        return false;
    };
    let host = rest.split(['/', '?', '#']).next().unwrap_or_default();
    ALLOWED_HOSTS.contains(&host)
}

pub fn parse_index(json: &str) -> Result<Index> {
    let index: Index =
        serde_json::from_str(json).context("Plik modrinth.index.json ma niepoprawny format")?;
    validate_index(&index)?;
    Ok(index)
}

pub fn validate_index(index: &Index) -> Result<()> {
    if index.format_version != 1 {
        bail!("Nieobsługiwana wersja formatu paczki: {}", index.format_version);
    }
    if index.game != "minecraft" {
        bail!("Paczka nie jest przeznaczona dla Minecrafta (game = {})", index.game);
    }
    if !index.dependencies.contains_key("minecraft") {
        bail!("Paczka nie podaje wersji Minecrafta");
    }
    if !index.dependencies.contains_key("neoforge") {
        bail!("Paczka nie jest paczką NeoForge (brak zależności neoforge)");
    }
    for f in &index.files {
        if !is_safe_relative_path(&f.path) {
            bail!("Niebezpieczna ścieżka pliku w paczce: {}", f.path);
        }
        if !is_valid_hex(Algo::Sha512, f.sha512()) {
            bail!("Plik {} nie ma poprawnej sumy SHA-512", f.path);
        }
        if f.downloads.is_empty() {
            bail!("Plik {} nie ma adresu do pobrania", f.path);
        }
        if let Some(bad) = f.downloads.iter().find(|u| !allowed_download(u)) {
            bail!("Niedozwolony adres pobierania dla {}: {}", f.path, bad);
        }
    }
    Ok(())
}

/// Odczytuje paczkę .mrpack z pamięci.
pub fn read_pack(bytes: &[u8]) -> Result<Pack> {
    let mut zip = zip::ZipArchive::new(Cursor::new(bytes))
        .context("Plik paczki nie jest poprawnym archiwum .mrpack")?;
    let json = {
        let mut f = zip
            .by_name("modrinth.index.json")
            .map_err(|_| anyhow!("W paczce brakuje pliku modrinth.index.json"))?;
        let mut s = String::new();
        f.read_to_string(&mut s).context("Nie udało się odczytać modrinth.index.json")?;
        s
    };
    let index = parse_index(&json)?;

    let mut common = BTreeMap::new();
    let mut client = BTreeMap::new();
    for i in 0..zip.len() {
        let mut entry = zip.by_index(i)?;
        if entry.is_dir() {
            continue;
        }
        let name = entry.name().replace('\\', "/");
        let (target, rel) = if let Some(r) = name.strip_prefix("overrides/") {
            (&mut common, r.to_string())
        } else if let Some(r) = name.strip_prefix("client-overrides/") {
            (&mut client, r.to_string())
        } else {
            continue;
        };
        if !is_safe_relative_path(&rel) {
            bail!("Niebezpieczna ścieżka w overrides: {name}");
        }
        let mut data = Vec::with_capacity(entry.size() as usize);
        entry.read_to_end(&mut data)?;
        target.insert(rel, data);
    }
    common.extend(client);
    Ok(Pack { index, overrides: common })
}

/// Porównanie wersji typu "0.2.0" / "0.10.1" (liczbowo, segment po segmencie).
pub fn compare_versions(a: &str, b: &str) -> Ordering {
    let parse = |s: &str| -> Vec<u64> {
        s.split(['.', '-', '+'])
            .map(|p| p.chars().take_while(|c| c.is_ascii_digit()).collect::<String>())
            .map(|p| p.parse().unwrap_or(0))
            .collect()
    };
    let (pa, pb) = (parse(a), parse(b));
    for i in 0..pa.len().max(pb.len()) {
        let o = pa.get(i).unwrap_or(&0).cmp(pb.get(i).unwrap_or(&0));
        if o != Ordering::Equal {
            return o;
        }
    }
    Ordering::Equal
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;
    use zip::write::SimpleFileOptions;

    const SHA: &str = "309e3b18e299b2bccf9128dbb05c2603a9860f7cd68858d23f8fdb8265ea85ec7fb1655c95b87c0a9522ae1fd6380b26e4a4c31207f9c7af80870fcc6207abad";

    fn index_json(files: &str) -> String {
        format!(
            r#"{{"formatVersion":1,"game":"minecraft","versionId":"0.2.0","name":"SnowSMP",
            "files":[{files}],"dependencies":{{"minecraft":"1.21.1","neoforge":"21.1.268"}}}}"#
        )
    }

    fn file(path: &str, client: &str) -> String {
        format!(
            r#"{{"path":"{path}","hashes":{{"sha1":"3b2001d8df61fe6dc03dcd5f5cd4a8f49821feb0","sha512":"{SHA}"}},
            "env":{{"client":"{client}","server":"required"}},
            "downloads":["https://cdn.modrinth.com/data/x/versions/y/a.jar"],"fileSize":10}}"#
        )
    }

    fn make_zip(index: &str, extra: &[(&str, &[u8])]) -> Vec<u8> {
        let mut buf = Cursor::new(Vec::new());
        {
            let mut z = zip::ZipWriter::new(&mut buf);
            let o = SimpleFileOptions::default();
            z.start_file("modrinth.index.json", o).unwrap();
            z.write_all(index.as_bytes()).unwrap();
            for (name, data) in extra {
                z.start_file(*name, o).unwrap();
                z.write_all(data).unwrap();
            }
            z.finish().unwrap();
        }
        buf.into_inner()
    }

    #[test]
    fn parsuje_indeks_i_filtruje_klienta() {
        let json = index_json(&[
            file("mods/a.jar", "required"),
            file("mods/serwerowy.jar", "unsupported"),
            file("mods/opcjonalny.jar", "optional"),
        ]
        .join(","));
        let pack = read_pack(&make_zip(&json, &[])).unwrap();
        assert_eq!(pack.index.version_id, "0.2.0");
        assert_eq!(pack.minecraft_version(), "1.21.1");
        assert_eq!(pack.neoforge_version(), "21.1.268");
        let paths: Vec<_> = pack.client_files().iter().map(|f| f.path.as_str()).collect();
        assert_eq!(paths, ["mods/a.jar", "mods/opcjonalny.jar"]);
    }

    #[test]
    fn brak_env_oznacza_plik_klienta() {
        let json = index_json(&format!(
            r#"{{"path":"mods/a.jar","hashes":{{"sha512":"{SHA}"}},"downloads":["https://cdn.modrinth.com/a.jar"]}}"#
        ));
        let idx = parse_index(&json).unwrap();
        assert!(idx.files[0].is_client());
    }

    #[test]
    fn odrzuca_wyjscie_poza_katalog() {
        for bad in ["../evil.jar", "mods/../../evil.jar", "/etc/x", "C:/Windows/x.dll", "mods\\..\\x"] {
            let json = index_json(&file(bad, "required"));
            assert!(parse_index(&json).is_err(), "powinno odrzucić {bad}");
        }
        assert!(is_safe_relative_path("mods/a.jar"));
        assert!(is_safe_relative_path("config/sub/x.toml"));
    }

    #[test]
    fn odrzuca_zla_sume_i_obcy_host() {
        let json = index_json(&file("mods/a.jar", "required").replace(SHA, "abc"));
        assert!(parse_index(&json).is_err());
        let json = index_json(&file("mods/a.jar", "required").replace("cdn.modrinth.com", "evil.example.com"));
        assert!(parse_index(&json).is_err());
        let json = index_json(&file("mods/a.jar", "required").replace("https://", "http://"));
        assert!(parse_index(&json).is_err());
    }

    #[test]
    fn wymaga_neoforge() {
        let json = index_json("").replace(r#","neoforge":"21.1.268""#, "");
        let err = parse_index(&json).unwrap_err().to_string();
        assert!(err.contains("NeoForge"), "{err}");
    }

    #[test]
    fn client_overrides_wygrywaja() {
        let json = index_json(&file("mods/a.jar", "required"));
        let zip = make_zip(
            &json,
            &[
                ("overrides/mods/snowsmp.jar", b"mod"),
                ("overrides/config/a.toml", b"wspolny"),
                ("client-overrides/config/a.toml", b"klient"),
                ("inne/plik.txt", b"pomijany"),
            ],
        );
        let pack = read_pack(&zip).unwrap();
        assert_eq!(pack.overrides.len(), 2);
        assert_eq!(pack.overrides["mods/snowsmp.jar"], b"mod");
        assert_eq!(pack.overrides["config/a.toml"], b"klient");
    }

    #[test]
    fn odrzuca_niebezpieczne_overrides() {
        let json = index_json(&file("mods/a.jar", "required"));
        let zip = make_zip(&json, &[("overrides/../../zlo.dll", b"x")]);
        assert!(read_pack(&zip).is_err());
    }

    #[test]
    fn niepoprawne_archiwum() {
        assert!(read_pack(b"to nie jest zip").is_err());
        let zip = make_zip("{}", &[]);
        assert!(read_pack(&zip).is_err());
    }

    #[test]
    fn porownanie_wersji() {
        assert_eq!(compare_versions("0.2.0", "0.2.0"), Ordering::Equal);
        assert_eq!(compare_versions("0.10.0", "0.9.9"), Ordering::Greater);
        assert_eq!(compare_versions("0.2", "0.2.1"), Ordering::Less);
        assert_eq!(compare_versions("1.0.0-beta", "1.0.0"), Ordering::Equal);
    }

    #[test]
    fn prawdziwa_paczka_z_repo_jesli_jest() {
        // Jeśli w repo jest zbudowany SnowSMP.mrpack, sprawdź że launcher go przyjmuje.
        let p = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../SnowSMP.mrpack");
        if let Ok(bytes) = std::fs::read(p) {
            let pack = read_pack(&bytes).unwrap();
            assert!(!pack.client_files().is_empty());
        }
    }
}
