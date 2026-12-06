//! Logowanie kontem Microsoft: OAuth 2.0 device code -> Xbox Live -> XSTS -> Minecraft Services.
//! Token odświeżania trzymany wyłącznie w systemowym magazynie poświadczeń (Windows Credential Manager).

use anyhow::{anyhow, bail, Context, Result};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::time::{Duration, Instant};

const MS_DEVICE: &str = "https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode";
const MS_TOKEN: &str = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token";
const SCOPE: &str = "XboxLive.signin offline_access";
const KEYRING_SERVICE: &str = "SnowSMP Launcher";
const KEYRING_USER: &str = "microsoft-refresh-token";
const CHUNK: usize = 1000;

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DeviceCode {
    pub user_code: String,
    pub verification_uri: String,
    pub expires_in: u64,
    pub interval: u64,
    #[serde(skip_serializing)]
    pub device_code: String,
    #[serde(default)]
    pub message: String,
}

#[derive(Debug, Clone)]
pub struct Session {
    pub name: String,
    pub uuid: String,
    pub access_token: String,
    pub expires: Instant,
}

#[derive(Deserialize)]
struct MsToken {
    access_token: String,
    refresh_token: Option<String>,
}

fn need_client_id(client_id: &str) -> Result<()> {
    if client_id.trim().is_empty() {
        bail!("Brak Client ID aplikacji Azure w pliku konfiguracyjnym (azureClientId). Zobacz README launchera.");
    }
    Ok(())
}

pub async fn start_device_flow(http: &reqwest::Client, client_id: &str) -> Result<DeviceCode> {
    need_client_id(client_id)?;
    let resp = http
        .post(MS_DEVICE)
        .form(&[("client_id", client_id), ("scope", SCOPE)])
        .send()
        .await
        .context("Brak połączenia z serwerem logowania Microsoft")?;
    let status = resp.status();
    let body: Value = resp.json().await.unwrap_or(Value::Null);
    if !status.is_success() {
        let desc = body["error_description"].as_str().unwrap_or_default();
        if desc.contains("AADSTS7000218") || desc.contains("public client") {
            bail!("Aplikacja Azure nie ma włączonych „public client flows”. Włącz je w Azure (Authentication → Allow public client flows).");
        }
        bail!("Microsoft odrzucił prośbę o kod logowania: {}", first_line(desc));
    }
    serde_json::from_value(body).context("Niepoprawna odpowiedź serwera logowania")
}

fn first_line(s: &str) -> &str {
    s.lines().next().unwrap_or(s)
}

/// Czeka, aż użytkownik wpisze kod w przeglądarce. `cancelled` przerywa oczekiwanie.
pub async fn poll_device_flow(
    http: &reqwest::Client,
    client_id: &str,
    code: &DeviceCode,
    cancelled: impl Fn() -> bool,
) -> Result<String> {
    let mut interval = code.interval.max(2);
    let deadline = Instant::now() + Duration::from_secs(code.expires_in);
    loop {
        tokio::time::sleep(Duration::from_secs(interval)).await;
        if cancelled() {
            bail!("Logowanie anulowane");
        }
        if Instant::now() > deadline {
            bail!("Kod logowania wygasł. Spróbuj ponownie.");
        }
        let resp = http
            .post(MS_TOKEN)
            .form(&[
                ("grant_type", "urn:ietf:params:oauth:grant-type:device_code"),
                ("client_id", client_id),
                ("device_code", &code.device_code),
            ])
            .send()
            .await
            .context("Brak połączenia z serwerem logowania Microsoft")?;
        let body: Value = resp.json().await.unwrap_or(Value::Null);
        match body["error"].as_str() {
            None => {
                let t: MsToken = serde_json::from_value(body)?;
                if let Some(r) = &t.refresh_token {
                    store_refresh_token(r)?;
                }
                return Ok(t.access_token);
            }
            Some("authorization_pending") => {}
            Some("slow_down") => interval += 5,
            Some("authorization_declined") => bail!("Odmówiono zgody na logowanie."),
            Some("expired_token") => bail!("Kod logowania wygasł. Spróbuj ponownie."),
            Some(other) => bail!("Błąd logowania Microsoft: {other}"),
        }
    }
}

/// Odświeża token Microsoft z zapisanego w systemie tokenu odświeżania.
pub async fn refresh(http: &reqwest::Client, client_id: &str) -> Result<Option<String>> {
    need_client_id(client_id)?;
    let Some(refresh) = load_refresh_token() else { return Ok(None) };
    let resp = http
        .post(MS_TOKEN)
        .form(&[
            ("grant_type", "refresh_token"),
            ("client_id", client_id),
            ("refresh_token", refresh.as_str()),
            ("scope", SCOPE),
        ])
        .send()
        .await
        .context("Brak połączenia z serwerem logowania Microsoft")?;
    if !resp.status().is_success() {
        // token unieważniony (np. zmiana hasła) – trzeba zalogować się ponownie
        clear_refresh_token();
        return Ok(None);
    }
    let t: MsToken = resp.json().await.context("Niepoprawna odpowiedź serwera logowania")?;
    if let Some(r) = &t.refresh_token {
        store_refresh_token(r)?;
    }
    Ok(Some(t.access_token))
}

fn xsts_error(code: u64) -> &'static str {
    match code {
        2148916233 => "To konto Microsoft nie ma profilu Xbox. Zaloguj się raz na minecraft.net lub xbox.com, aby go utworzyć.",
        2148916235 => "Usługi Xbox Live są niedostępne w kraju tego konta.",
        2148916236 | 2148916237 => "Konto wymaga weryfikacji wieku na stronie Xbox.",
        2148916238 => "To konto dziecka – musi zostać dodane do rodziny Microsoft przez osobę dorosłą.",
        _ => "Xbox Live odrzucił logowanie.",
    }
}

/// Pełny łańcuch: token Microsoft -> Xbox Live -> XSTS -> Minecraft, plus sprawdzenie, czy konto ma grę.
pub async fn minecraft_login(http: &reqwest::Client, ms_token: &str) -> Result<Session> {
    let xbl: Value = http
        .post("https://user.auth.xboxlive.com/user/authenticate")
        .json(&json!({
            "Properties": {"AuthMethod": "RPS", "SiteName": "user.auth.xboxlive.com", "RpsTicket": format!("d={ms_token}")},
            "RelyingParty": "http://auth.xboxlive.com",
            "TokenType": "JWT"
        }))
        .send()
        .await
        .context("Brak połączenia z Xbox Live")?
        .error_for_status()
        .context("Xbox Live odrzucił token Microsoft")?
        .json()
        .await?;
    let xbl_token = xbl["Token"].as_str().ok_or_else(|| anyhow!("Brak tokenu Xbox Live"))?;
    let uhs = xbl.pointer("/DisplayClaims/xui/0/uhs").and_then(Value::as_str).unwrap_or_default().to_string();

    let resp = http
        .post("https://xsts.auth.xboxlive.com/xsts/authorize")
        .json(&json!({
            "Properties": {"SandboxId": "RETAIL", "UserTokens": [xbl_token]},
            "RelyingParty": "rp://api.minecraftservices.com/",
            "TokenType": "JWT"
        }))
        .send()
        .await
        .context("Brak połączenia z Xbox Live (XSTS)")?;
    let status = resp.status();
    let xsts: Value = resp.json().await.unwrap_or(Value::Null);
    if !status.is_success() {
        bail!("{}", xsts_error(xsts["XErr"].as_u64().unwrap_or(0)));
    }
    let xsts_token = xsts["Token"].as_str().ok_or_else(|| anyhow!("Brak tokenu XSTS"))?;

    let resp = http
        .post("https://api.minecraftservices.com/authentication/login_with_xbox")
        .json(&json!({"identityToken": format!("XBL3.0 x={uhs};{xsts_token}")}))
        .send()
        .await
        .context("Brak połączenia z serwerami Minecrafta")?;
    let status = resp.status();
    let mc: Value = resp.json().await.unwrap_or(Value::Null);
    if status.as_u16() == 403 {
        bail!("Ta aplikacja Azure nie ma jeszcze dostępu do Minecraft API (Mojang musi zatwierdzić Client ID). Zobacz README.");
    }
    if !status.is_success() {
        bail!("Serwery Minecrafta odrzuciły logowanie (kod {})", status.as_u16());
    }
    let token = mc["access_token"].as_str().ok_or_else(|| anyhow!("Brak tokenu Minecrafta"))?.to_string();
    let expires_in = mc["expires_in"].as_u64().unwrap_or(3600);

    let resp = http
        .get("https://api.minecraftservices.com/minecraft/profile")
        .bearer_auth(&token)
        .send()
        .await
        .context("Brak połączenia z serwerami Minecrafta")?;
    if resp.status().as_u16() == 404 {
        bail!("To konto nie ma kupionego Minecraft: Java Edition (ani profilu gracza).");
    }
    let profile: Value = resp.error_for_status().context("Nie udało się pobrać profilu gracza")?.json().await?;
    Ok(Session {
        name: profile["name"].as_str().unwrap_or_default().to_string(),
        uuid: profile["id"].as_str().unwrap_or_default().to_string(),
        access_token: token,
        expires: Instant::now() + Duration::from_secs(expires_in.saturating_sub(300)),
    })
}

// ---------- magazyn systemowy ----------
// Windows Credential Manager ogranicza rozmiar jednego wpisu, więc dłuższy token dzielimy na części.

fn entry(i: Option<usize>) -> Result<keyring::Entry> {
    let user = match i {
        None => KEYRING_USER.to_string(),
        Some(i) => format!("{KEYRING_USER}-{i}"),
    };
    keyring::Entry::new(KEYRING_SERVICE, &user).map_err(|e| anyhow!("Magazyn poświadczeń systemu niedostępny: {e}"))
}

pub fn store_refresh_token(token: &str) -> Result<()> {
    clear_refresh_token();
    let parts: Vec<String> = token.as_bytes().chunks(CHUNK).map(|c| String::from_utf8_lossy(c).into_owned()).collect();
    for (i, p) in parts.iter().enumerate() {
        entry(Some(i))?.set_password(p).map_err(|e| anyhow!("Nie udało się zapisać tokenu w systemie: {e}"))?;
    }
    entry(None)?
        .set_password(&parts.len().to_string())
        .map_err(|e| anyhow!("Nie udało się zapisać tokenu w systemie: {e}"))
}

pub fn load_refresh_token() -> Option<String> {
    let n: usize = entry(None).ok()?.get_password().ok()?.parse().ok()?;
    let mut out = String::new();
    for i in 0..n {
        out.push_str(&entry(Some(i)).ok()?.get_password().ok()?);
    }
    (!out.is_empty()).then_some(out)
}

pub fn clear_refresh_token() {
    if let Ok(e) = entry(None) {
        if let Some(n) = e.get_password().ok().and_then(|s| s.parse::<usize>().ok()) {
            for i in 0..n {
                if let Ok(p) = entry(Some(i)) {
                    let _ = p.delete_credential();
                }
            }
        }
        let _ = e.delete_credential();
    }
}
