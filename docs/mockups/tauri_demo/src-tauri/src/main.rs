// Demo shell: shows ../src/index.html in a native window. No Python backend here;
// in a real app ODReview's Python would run as a sidecar process.
fn main() {
    tauri::Builder::default()
        .run(tauri::generate_context!())
        .expect("error while running the demo");
}
