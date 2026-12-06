//! Konfiguracja launchera, ustawienia użytkownika i ścieżki w %APPDATA%\SnowSMP.

use anyhow::{Context, Result};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::path::{Path, PathBuf};

/// Konfiguracja z pliku (wbudowany `config.json`, nadpisywany przez `%APPDATA%\SnowSMP\config.json`).
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", default)]
pub struct Config {
    /// Client ID aplikacji Azure (Microsoft Entra) z dostępem do Minecraft API.
    pub azure_client_id: String,
    /// Adres serwera, z którym gra łączy się po starcie (quickPlayMultiplayer), np. "mc.example.pl:25565".
    pub server_address: String,
    /// Adres najnowszej paczki (.mrpack albo sam modrinth.index.json).
    pub pack_update_url: String,
    /// Projekt shader packa na Modrinth (pobierany tylko za zgodą użytkownika).
    pub shader_pack_project: String,
}

/// Scala dwa obiekty JSON: niepuste wartości z `over` wygrywają.
pub fn merge_json(base: &mut Value, over: &Value) {
    if let (Value::Object(b), Value::Object(o)) = (base, over) {
        for (k, v) in o {
            let empty = matches!(v, Value::Null) || v.as_str().is_some_and(|s| s.trim().is_empty());
            if !empty {
                b.insert(k.clone(), v.clone());
            }
        }
    }
}

impl Config {
    pub fn load(bundled: Option<&Path>, user: &Path) -> Result<Config> {
        let mut v = serde_json::json!({});
        for p in bundled.into_iter().chain(std::iter::once(user)) {
            if p.is_file() {
                let text = std::fs::read_to_string(p)
                    .with_context(|| format!("Nie można odczytać konfiguracji {}", p.display()))?;
                let over: Value = serde_json::from_str(text.trim_start_matches('\u{feff}'))
                    .with_context(|| format!("Plik konfiguracyjny {} ma błąd składni JSON", p.display()))?;
                merge_json(&mut v, &over);
            }
        }
        Ok(serde_json::from_value(v)?)
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", default)]
pub struct Settings {
    pub ram_mb: u32,
    pub shaders_enabled: bool,
    pub shader_file: Option<String>,
    pub account_name: Option<String>,
    pub account_uuid: Option<String>,
}

impl Default for Settings {
    fn default() -> Self {
        Settings { ram_mb: 6144, shaders_enabled: false, shader_file: None, account_name: None, account_uuid: None }
    }
}

impl Settings {
    pub fn load(path: &Path) -> Settings {
        std::fs::read_to_string(path)
            .ok()
            .and_then(|t| serde_json::from_str(&t).ok())
            .unwrap_or_default()
    }

    pub fn save(&self, path: &Path) -> Result<()> {
        if let Some(d) = path.parent() {
            std::fs::create_dir_all(d)?;
        }
        std::fs::write(path, serde_json::to_string_pretty(self)?)
            .context("Nie udało się zapisać ustawień")
    }
}

/// Wszystkie katalogi launchera.
#[derive(Debug, Clone)]
pub struct Paths {
    pub root: PathBuf,
}

impl Paths {
    pub fn from_env() -> Result<Paths> {
        let appdata = std::env::var_os("APPDATA").context("Brak zmiennej środowiskowej APPDATA")?;
        Ok(Paths { root: PathBuf::from(appdata).join("SnowSMP") })
    }
    pub fn java_dir(&self) -> PathBuf {
        self.root.join("runtime").join("java-21")
    }
    pub fn mc_dir(&self) -> PathBuf {
        self.root.join("minecraft")
    }
    pub fn instance(&self) -> PathBuf {
        self.root.join("instance")
    }
    pub fn pack_file(&self) -> PathBuf {
        self.root.join("pack").join("SnowSMP.mrpack")
    }
    pub fn settings_file(&self) -> PathBuf {
        self.root.join("settings.json")
    }
    pub fn user_config(&self) -> PathBuf {
        self.root.join("config.json")
    }
    pub fn logs_dir(&self) -> PathBuf {
        self.root.join("logs")
    }
    pub fn tmp(&self) -> PathBuf {
        self.root.join("tmp")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn konfiguracja_uzytkownika_nadpisuje_wbudowana() {
        let d = tempfile::tempdir().unwrap();
        let a = d.path().join("a.json");
        let b = d.path().join("b.json");
        std::fs::write(&a, r#"{"azureClientId":"","serverAddress":"a:1","packUpdateUrl":"https://x"}"#).unwrap();
        std::fs::write(&b, "\u{feff}{\"azureClientId\":\"abc\",\"serverAddress\":\"\"}").unwrap();
        let c = Config::load(Some(&a), &b).unwrap();
        assert_eq!(c.azure_client_id, "abc");
        assert_eq!(c.server_address, "a:1"); // pusty napis nie kasuje wartości
        assert_eq!(c.pack_update_url, "https://x");
    }

    #[test]
    fn zly_json_daje_czytelny_blad() {
        let d = tempfile::tempdir().unwrap();
        let a = d.path().join("a.json");
        std::fs::write(&a, "{zle").unwrap();
        let e = Config::load(Some(&a), &d.path().join("brak.json")).unwrap_err();
        assert!(format!("{e:#}").contains("błąd składni"));
    }
}
