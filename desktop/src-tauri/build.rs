fn main() {
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows") {
        let app = tauri_build::AppManifest::new().commands(&["exchange", "pick", "reconnect"]);
        tauri_build::try_build(tauri_build::Attributes::new().app_manifest(app))
            .expect("invalid desktop resources");
    }
}
