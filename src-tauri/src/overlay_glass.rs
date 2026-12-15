//! Native glass behind the recording overlay (macOS) and the wallpaper accent.
//!
//! The overlay webview is transparent. The page reports where its card is
//! ("overlay-glass": x, y, w, h, radius, alpha) and a native glass view
//! (NSGlassEffectView on macOS 26, else NSVisualEffectView) follows it.
//! The accent is the strongest wallpaper hue, same algorithm as the nvkv
//! terminal; the page turns it into hsl(hue, 85%, 68% dark / 53% light).

use tauri::AppHandle;

#[cfg(not(target_os = "macos"))]
pub fn init(_: &AppHandle) {}
#[cfg(not(target_os = "macos"))]
pub fn refresh_accent(_: &AppHandle) {}

#[cfg(target_os = "macos")]
pub use mac::{init, refresh_accent};

#[cfg(target_os = "macos")]
mod mac {
    use super::*;
    use objc2::rc::{Allocated, Retained};
    use objc2::runtime::AnyClass;
    use objc2::{msg_send, sel, MainThreadMarker};
    use objc2_foundation::NSObjectProtocol;
    use objc2_app_kit::{
        NSView, NSVisualEffectBlendingMode, NSVisualEffectMaterial, NSVisualEffectState,
        NSVisualEffectView, NSWindow, NSWindowOrderingMode,
    };
    use objc2_foundation::{NSPoint, NSRect, NSSize};
    use std::cell::RefCell;
    use std::path::{Path, PathBuf};
    use std::sync::Mutex;
    use std::time::SystemTime;
    use tauri::{Emitter, Listener, Manager};

    thread_local! {
        static GLASS: RefCell<Option<Retained<NSView>>> = const { RefCell::new(None) };
    }

    pub fn init(app: &AppHandle) {
        let handle = app.clone();
        app.listen("overlay-glass", move |ev| {
            let Ok(r) = serde_json::from_str::<Vec<f64>>(ev.payload()) else {
                return;
            };
            if r.len() != 6 {
                return;
            }
            let h = handle.clone();
            let _ = handle.run_on_main_thread(move || place(&h, &r));
        });
        refresh_accent(app);
    }

    fn make_view(mtm: MainThreadMarker) -> Retained<NSView> {
        if let Some(cls) = AnyClass::get(c"NSGlassEffectView") {
            let a: Allocated<NSView> = unsafe { msg_send![cls, alloc] };
            return unsafe { msg_send![a, init] };
        }
        let v = NSVisualEffectView::new(mtm);
        v.setMaterial(NSVisualEffectMaterial::HUDWindow);
        v.setBlendingMode(NSVisualEffectBlendingMode::BehindWindow);
        v.setState(NSVisualEffectState::Active);
        v.setWantsLayer(true);
        Retained::into_super(v)
    }

    fn place(app: &AppHandle, r: &[f64]) {
        let (Some(mtm), Some(w)) = (
            MainThreadMarker::new(),
            app.get_webview_window("recording_overlay"),
        ) else {
            return;
        };
        let Ok(ptr) = w.ns_window() else { return };
        let win: &NSWindow = unsafe { &*(ptr as *const NSWindow) };
        let Some(content) = win.contentView() else {
            return;
        };
        GLASS.with(|g| {
            let mut g = g.borrow_mut();
            if g.is_none() {
                let v = make_view(mtm);
                content.addSubview_positioned_relativeTo(&v, NSWindowOrderingMode::Below, None);
                *g = Some(v);
            }
            let v = g.as_ref().unwrap();
            let (x, top, cw, ch, radius, alpha) = (r[0], r[1], r[2], r[3], r[4], r[5]);
            let bounds = content.bounds();
            let y = if content.isFlipped() {
                top
            } else {
                bounds.size.height - top - ch
            };
            v.setFrame(NSRect::new(NSPoint::new(x, y), NSSize::new(cw, ch)));
            v.setAlphaValue(if cw < 1.0 { 0.0 } else { alpha });
            unsafe {
                if v.respondsToSelector(sel!(setCornerRadius:)) {
                    let _: () = msg_send![&**v, setCornerRadius: radius];
                } else if let Some(layer) = v.layer() {
                    let _: () = msg_send![&*layer, setCornerRadius: radius];
                    let _: () = msg_send![&*layer, setMasksToBounds: true];
                }
            }
        });
    }

    // ---- wallpaper accent (port of nvkv src/ui/wallpaper.rs) ----

    /// Wallpaper identity (file, mtime) already read, and the hue it gave.
    static SEEN: Mutex<Option<(Option<SystemTime>, PathBuf)>> = Mutex::new(None);
    static HUE: Mutex<Option<u32>> = Mutex::new(None);

    /// Emits the cached hue now and re-reads the wallpaper if it changed.
    /// Call on the main thread (NSScreen).
    pub fn refresh_accent(app: &AppHandle) {
        let _ = app.emit_to("recording_overlay", "overlay-accent", *HUE.lock().unwrap());
        let Some(path) = picture() else {
            return;
        };
        let now = (path.metadata().and_then(|m| m.modified()).ok(), path);
        if SEEN.lock().unwrap().as_ref() == Some(&now) {
            return;
        }
        *SEEN.lock().unwrap() = Some(now.clone());
        let app = app.clone();
        std::thread::spawn(move || {
            let found = read(&now.1);
            *HUE.lock().unwrap() = found;
            let _ = app.emit_to("recording_overlay", "overlay-accent", found);
        });
    }

    fn picture() -> Option<PathBuf> {
        let screen = objc2_app_kit::NSScreen::mainScreen(MainThreadMarker::new()?)?;
        let url =
            objc2_app_kit::NSWorkspace::sharedWorkspace().desktopImageURLForScreen(&screen)?;
        let path = PathBuf::from(url.path()?.to_string());
        // Opening these would raise the system's permission window.
        let home = PathBuf::from(std::env::var_os("HOME")?);
        let guarded = ["Desktop", "Documents", "Downloads"];
        (!guarded.iter().any(|d| path.starts_with(home.join(d)))).then_some(path)
    }

    fn read(path: &Path) -> Option<u32> {
        let out = std::env::temp_dir().join(format!("handy-wallpaper-{}.bmp", std::process::id()));
        let done = std::process::Command::new("/usr/bin/sips")
            .args(["-s", "format", "bmp", "-Z", "48"])
            .arg(path)
            .arg("--out")
            .arg(&out)
            .output()
            .ok()?;
        let data = done
            .status
            .success()
            .then(|| std::fs::read(&out).ok())
            .flatten();
        let _ = std::fs::remove_file(&out);
        hue(bmp(&data?)?.into_iter())
    }

    /// The pixels of an uncompressed 24 or 32 bit BMP, which is what sips writes.
    pub(super) fn bmp(data: &[u8]) -> Option<Vec<[u8; 3]>> {
        let int = |at: usize| Some(i32::from_le_bytes(data.get(at..at + 4)?.try_into().ok()?));
        let (start, width, height) = (
            int(10)? as usize,
            int(18)? as usize,
            int(22)?.unsigned_abs() as usize,
        );
        let step = *data.get(28)? as usize / 8;
        if step < 3 || width > 512 || height > 512 {
            return None;
        }
        let row = (width * step).div_ceil(4) * 4;
        let mut out = Vec::new();
        for y in 0..height {
            for x in 0..width {
                let at = start + y * row + x * step;
                let p = data.get(at..at + 3)?;
                out.push([p[2], p[1], p[0]]);
            }
        }
        Some(out)
    }

    /// The hue that carries the most colour, in tenths of a degree.
    pub(super) fn hue(pixels: impl Iterator<Item = [u8; 3]>) -> Option<u32> {
        const BINS: usize = 24;
        let mut weight = [0f32; BINS];
        // Each bin keeps its mean as a vector, so red does not average to cyan.
        let mut sum = [(0f32, 0f32); BINS];
        let mut count = 0f32;
        for [r, g, b] in pixels {
            count += 1.;
            let [r, g, b] = [r, g, b].map(|v| v as f32 / 255.);
            let max = r.max(g).max(b);
            let chroma = max - r.min(g).min(b);
            if chroma < 0.02 {
                continue;
            }
            let sixth = if max == r {
                ((g - b) / chroma).rem_euclid(6.)
            } else if max == g {
                (b - r) / chroma + 2.
            } else {
                (r - g) / chroma + 4.
            };
            let turn = sixth / 6.;
            let bin = (turn * BINS as f32) as usize % BINS;
            weight[bin] += chroma;
            let (sin, cos) = (turn * std::f32::consts::TAU).sin_cos();
            sum[bin].0 += cos * chroma;
            sum[bin].1 += sin * chroma;
        }
        if count == 0. || weight.iter().sum::<f32>() / count < 0.03 {
            return None;
        }
        let near = |i: usize| {
            weight[(i + BINS - 1) % BINS] / 2. + weight[i] + weight[(i + 1) % BINS] / 2.
        };
        let best = (0..BINS).max_by(|a, b| near(*a).total_cmp(&near(*b)))?;
        let turn = sum[best].1.atan2(sum[best].0) / std::f32::consts::TAU;
        Some((turn.rem_euclid(1.) * 3600.) as u32 % 3600)
    }

    #[cfg(test)]
    mod tests {
        use super::*;

        #[test]
        fn strongest_hue_wins_and_grey_gives_none() {
            let grey = std::iter::repeat_n([120, 121, 120], 100);
            assert_eq!(hue(grey.clone()), None);
            let blue = std::iter::repeat_n([20, 60, 220], 40);
            let found = hue(grey.chain(blue)).unwrap();
            assert!((2200..2400).contains(&found), "{found}");
        }
    }
}
