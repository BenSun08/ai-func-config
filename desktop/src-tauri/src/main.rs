#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]

#[cfg(windows)]
mod job;
#[cfg(windows)]
mod window;
#[cfg(any(windows, test))]
mod worker;

#[cfg(windows)]
fn main() {
    window::run();
}

#[cfg(not(windows))]
fn main() {
    eprintln!("BusConfig requires Windows 10/11 x64 and WebView2.");
    std::process::exit(1);
}
