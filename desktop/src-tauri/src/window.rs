use crate::worker::{allowed, picker, Reply, Worker};
use serde_json::{json, Value};
use std::{
    path::PathBuf,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
};
use tauri::{
    webview::NewWindowResponse, Manager, State, WebviewUrl, WebviewWindow, WebviewWindowBuilder,
};

struct Host {
    home: PathBuf,
    child: Mutex<Option<Worker>>,
    busy: AtomicBool,
}

struct Permit(Arc<Host>);
impl Drop for Permit {
    fn drop(&mut self) {
        self.0.busy.store(false, Ordering::Release);
    }
}

fn authorize(label: &str, host: &Arc<Host>) -> Result<Permit, String> {
    if label != "main" {
        return Err("FORBIDDEN".into());
    }
    if host.busy.swap(true, Ordering::Acquire) {
        return Err("BUSY".into());
    }
    Ok(Permit(host.clone()))
}

enum Action {
    Message(Value),
    Pick(String),
    Reconnect,
}

async fn dispatch(window: WebviewWindow, host: State<'_, Arc<Host>>, action: Action) -> Reply {
    let permit = authorize(window.label(), host.inner())?;
    tauri::async_runtime::spawn_blocking(move || {
        let host = &permit.0;
        let mut active = host.child.lock().map_err(|_| "DISCONNECTED")?;
        match action {
            Action::Reconnect => {
                drop(active.take());
                let mut worker = Worker::connect(&host.home)?;
                let health = worker.call(json!({"op":"health"}))?;
                *active = Some(worker);
                Ok(health)
            }
            Action::Message(body) if allowed(&body) => {
                active.as_mut().ok_or("DISCONNECTED")?.call(body)
            }
            Action::Message(_) => Err("FORBIDDEN".into()),
            Action::Pick(purpose) => {
                let worker = active.as_mut().ok_or("DISCONNECTED")?;
                let dialog = rfd::FileDialog::new().set_parent(&window);
                let path = if picker(&purpose)? {
                    dialog.pick_folder()
                } else if purpose == "library" {
                    dialog
                        .add_filter("Word / Excel", &["docx", "xlsx"])
                        .pick_file()
                } else {
                    dialog.add_filter("Excel", &["xlsx"]).pick_file()
                }
                .ok_or("CANCELLED")?;
                let name = path.file_name().and_then(|x| x.to_str()).unwrap_or("");
                let mut grant = worker.call(json!({"op":"host.grant","purpose":purpose,
                    "path":path.to_str().ok_or("INVALID_PATH")?}))?;
                grant["name"] = json!(name);
                Ok(grant)
            }
        }
    })
    .await
    .map_err(|_| "DISCONNECTED".to_owned())?
}

#[tauri::command]
async fn exchange(window: WebviewWindow, host: State<'_, Arc<Host>>, body: Value) -> Reply {
    dispatch(window, host, Action::Message(body)).await
}
#[tauri::command]
async fn pick(window: WebviewWindow, host: State<'_, Arc<Host>>, purpose: String) -> Reply {
    dispatch(window, host, Action::Pick(purpose)).await
}
#[tauri::command]
async fn reconnect(window: WebviewWindow, host: State<'_, Arc<Host>>) -> Reply {
    dispatch(window, host, Action::Reconnect).await
}

fn local(url: &tauri::Url) -> bool {
    matches!(
        url.as_str(),
        "http://tauri.localhost/" | "http://tauri.localhost/index.html"
    )
}

const BROWSER_ARGS: &str = concat!(
    "--disable-features=msWebOOUI,msPdfOOUI ",
    "--disable-background-networking --force-renderer-accessibility"
);

pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![exchange, pick, reconnect])
        .setup(|app| {
            let home = app.path().app_local_data_dir()?.join("projects");
            app.manage(Arc::new(Host {
                home,
                child: Mutex::new(None),
                busy: AtomicBool::new(false),
            }));
            WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("BusConfig")
                .inner_size(1280., 840.)
                .min_inner_size(640., 420.)
                .prevent_overflow_with_margin(tauri::LogicalSize::new(24., 24.))
                .center()
                .incognito(true)
                .devtools(false)
                .additional_browser_args(BROWSER_ARGS)
                .on_navigation(local)
                .on_new_window(|_, _| NewWindowResponse::Deny)
                .build()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("desktop startup failed");
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_local_main_has_one_slot() {
        let host = Arc::new(Host {
            home: PathBuf::new(),
            child: Mutex::new(None),
            busy: AtomicBool::new(false),
        });
        assert!(authorize("popup", &host).is_err());
        let held = authorize("main", &host).unwrap();
        assert!(authorize("main", &host).is_err());
        drop(held);
        assert!(authorize("main", &host).is_ok());
        assert!(local(&"http://tauri.localhost/index.html".parse().unwrap()));
        for s in [
            "http://tauri.localhost/other",
            "http://tauri.localhost.example.org/",
            "file:///C:/test",
            "https://example.org/",
            "data:text/plain,example",
        ] {
            assert!(!local(&s.parse().unwrap()));
        }
    }
}
