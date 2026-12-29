//! One bounded request at a time. The I/O thread owns both ends of the
//! exchange so a stuck write is covered by the same deadline as a stuck read.
use serde_json::{json, Value};
use std::{
    io::{Read, Write},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::mpsc::{sync_channel, Receiver, SyncSender},
    thread,
    time::{Duration, SystemTime, UNIX_EPOCH},
};

const MAX: usize = 1_048_576;
const DEAD: &str = "DISCONNECTED";
const TIMEOUT: Duration = Duration::from_secs(120);
pub type Reply = Result<Value, String>;

pub fn allowed(body: &Value) -> bool {
    matches!(
        body.get("op").and_then(Value::as_str),
        Some(
            "health"
                | "read"
                | "project.create"
                | "project.open"
                | "project.close"
                | "project.restore"
                | "project.upgrade"
                | "project.backup"
                | "library.import"
                | "library.publish"
                | "experience.import"
                | "experience.test"
                | "experience.publish"
                | "library.select"
                | "experience.clone"
                | "experience.retire"
                | "experience.select"
                | "experience.edit"
                | "experience.export"
                | "order.preview"
                | "order.bind"
                | "connection.set"
                | "run.start"
                | "run.resume"
                | "run.status"
                | "run.cancel"
                | "review.preview"
                | "review.commit"
                | "review.confirm"
                | "export.pair"
                | "export.recover"
                | "compare.template"
                | "compare"
        )
    )
}

pub fn picker(purpose: &str) -> Result<bool, String> {
    match purpose {
        "library" | "vehicle" | "pins" | "switches" | "logic" | "experience" | "template"
        | "reference" => Ok(false),
        "destination" | "backup" | "restore" => Ok(true),
        _ => Err("FORBIDDEN".into()),
    }
}

fn interpreter() -> Result<PathBuf, String> {
    if cfg!(debug_assertions) || cfg!(test) {
        let suffix = if cfg!(windows) {
            "Scripts/python.exe"
        } else {
            "bin/python"
        };
        Ok(Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../.venv")
            .join(suffix))
    } else {
        let exe = std::env::current_exe().map_err(|_| DEAD)?;
        Ok(exe.parent().ok_or(DEAD)?.join("runtime/python.exe"))
    }
}

fn transfer(out: &mut impl Write, input: &mut impl Read, data: &[u8]) -> Option<Value> {
    out.write_all(&(data.len() as u32).to_be_bytes()).ok()?;
    out.write_all(data).ok()?;
    out.flush().ok()?;
    let mut size = [0; 4];
    input.read_exact(&mut size).ok()?;
    let n = u32::from_be_bytes(size) as usize;
    if n == 0 || n > MAX {
        return None;
    }
    let mut response = vec![0; n];
    input.read_exact(&mut response).ok()?;
    serde_json::from_slice(&response).ok()
}

pub struct Worker {
    child: Child,
    #[cfg(windows)]
    job: Option<std::os::windows::io::OwnedHandle>,
    sender: SyncSender<Vec<u8>>,
    receiver: Receiver<Value>,
    counter: u64,
    stopped: bool,
}

impl Worker {
    pub fn connect(home: &Path) -> Result<Self, String> {
        let mut command = Command::new(interpreter()?);
        command
            .args(["-I", "-B", "-m", "busconfig.desktop"])
            .env("BUSCONFIG_WORKSTATION_HOME", home);
        let mut worker = Self::spawn(command)?;
        let result = worker.send(
            json!({"op":"hello", "frame":MAX,"batch":8}),
            Duration::from_secs(30),
        )?;
        if result != json!({"version":1,"frame":MAX,"batch":8}) {
            return Err("VERSION_MISMATCH".into());
        }
        Ok(worker)
    }

    fn spawn(mut command: Command) -> Result<Self, String> {
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            use windows_sys::Win32::System::Threading::{CREATE_NO_WINDOW, CREATE_SUSPENDED};
            command.creation_flags(CREATE_NO_WINDOW | CREATE_SUSPENDED);
        }
        let mut child = command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|_| DEAD)?;
        #[cfg(windows)]
        let job = crate::job::contain(&child).map_err(|_| {
            let _ = child.kill();
            let _ = child.wait();
            DEAD
        })?;
        let mut input = child.stdout.take().unwrap();
        let mut out = child.stdin.take().unwrap();
        let (sender, incoming) = sync_channel::<Vec<u8>>(1);
        let (replies, receiver) = sync_channel(1);
        let worker = Self {
            child,
            #[cfg(windows)]
            job: Some(job),
            sender,
            receiver,
            counter: 0,
            stopped: false,
        };
        thread::Builder::new()
            .name("worker-pipe".into())
            .spawn(move || {
                while let Ok(data) = incoming.recv() {
                    let Some(value) = transfer(&mut out, &mut input, &data) else {
                        break;
                    };
                    if replies.send(value).is_err() {
                        break;
                    }
                }
            })
            .map_err(|_| DEAD)?;
        Ok(worker)
    }

    fn stop(&mut self) {
        if !self.stopped {
            self.stopped = true;
            #[cfg(windows)]
            drop(self.job.take());
            let _ = self.child.kill();
            let _ = self.child.wait();
        }
    }

    pub fn call(&mut self, body: Value) -> Reply {
        self.send(body, TIMEOUT)
    }

    fn send(&mut self, body: Value, timeout: Duration) -> Reply {
        if self.stopped || !matches!(self.child.try_wait(), Ok(None)) {
            self.stop();
            return Err(DEAD.into());
        }
        self.counter += 1;
        let id = self.counter.to_string();
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| "CLOCK")?;
        let data = serde_json::to_vec(&json!({"id":id,"expires":(now+timeout).as_millis(),
            "body":body,"v":1}))
        .map_err(|_| "INVALID_REQUEST")?;
        if data.len() > MAX {
            return Err("REQUEST_LIMIT".into());
        }
        let result = self.sender.try_send(data).map_err(|_| DEAD).and_then(|_| {
            self.receiver.recv_timeout(timeout).map_err(|e| match e {
                std::sync::mpsc::RecvTimeoutError::Timeout => "TIMEOUT",
                _ => DEAD,
            })
        });
        let Ok(mut value) = result else {
            self.stop();
            return Err(result.unwrap_err().into());
        };
        if value["v"] == 1
            && value["id"] == id
            && value.as_object().is_some_and(|o| {
                o.len() == 4 && o.contains_key("result") && o.contains_key("error")
            })
        {
            if value["result"].is_object() && value["error"].is_null() {
                return Ok(value["result"].take());
            }
            if let Some(code) = value["error"].as_str() {
                if value["result"].is_null()
                    && (1..=64).contains(&code.len())
                    && code
                        .bytes()
                        .all(|b| b.is_ascii_uppercase() || b.is_ascii_digit() || b == b'_')
                {
                    return Err(code.into());
                }
            }
        }
        self.stop();
        Err("INVALID_RESPONSE".into())
    }
}

impl Drop for Worker {
    fn drop(&mut self) {
        self.stop()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn home() -> PathBuf {
        std::env::temp_dir().join(format!("BusConfig 试验 {}", std::process::id()))
    }

    #[test]
    fn real_protocol_and_grants() {
        let mut worker = Worker::connect(&home()).unwrap();
        let path = home().join("车型 配置.xlsx");
        assert_eq!(
            worker
                .call(json!({"op":"host.grant","purpose":"vehicle","path":path}))
                .unwrap()["handle"]
                .as_str()
                .unwrap()
                .len(),
            48
        );
        let wire: Vec<Value> = serde_json::from_str(include_str!("../../tests/wire.json")).unwrap();
        for case in wire {
            assert!(allowed(&case["body"]));
            let response = worker.call(case["body"].clone());
            if let Some(code) = case["error"].as_str() {
                assert_eq!(response.unwrap_err(), code);
            } else {
                assert_eq!(response.unwrap(), case["result"]);
            }
        }
        assert_eq!(
            worker
                .call(json!({"op":"read","padding":"a".repeat(MAX)}))
                .unwrap_err(),
            "REQUEST_LIMIT"
        );
        assert!(worker.call(json!({"op":"health"})).is_ok());
    }

    #[test]
    fn no_implicit_restart_after_death() {
        for _ in 0..2 {
            let mut worker = Worker::connect(&home()).unwrap();
            worker.child.kill().unwrap();
            worker.child.wait().unwrap();
            assert_eq!(worker.call(json!({"op":"health"})).unwrap_err(), DEAD);
            assert_eq!(
                worker.call(json!({"op":"project.close"})).unwrap_err(),
                DEAD
            );
        }
    }

    #[test]
    fn timeout_stops_even_a_blocked_write() {
        let mut cmd = Command::new(interpreter().unwrap());
        cmd.args(["-I", "-c", "import time; time.sleep(30)"]);
        let mut worker = Worker::spawn(cmd).unwrap();
        let started = std::time::Instant::now();
        assert_eq!(
            worker
                .send(
                    json!({"op":"health","pad":"x".repeat(MAX/2)}),
                    Duration::from_millis(100)
                )
                .unwrap_err(),
            "TIMEOUT"
        );
        assert!(worker.child.try_wait().unwrap().is_some());
        assert!(started.elapsed() < Duration::from_secs(5));
    }

    #[test]
    fn frame_limits_and_allowlist() {
        for raw in [vec![0; 4], vec![255; 4], vec![0, 0, 0, 5, 1]] {
            assert!(transfer(&mut Vec::new(), &mut raw.as_slice(), b"x").is_none());
        }
        for op in [
            "host.grant",
            "execute",
            "shell.open",
            "hello",
            "fs.read",
            "HEALTH",
            "",
        ] {
            assert!(!allowed(&json!({"op":op})));
        }
        assert!(picker("C:\\private").is_err());
        assert!(picker("destination").unwrap());
        assert!(!picker("vehicle").unwrap());
    }
}
