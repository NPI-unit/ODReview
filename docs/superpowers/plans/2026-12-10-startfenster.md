# Startfenster Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Show a start picture straight after the double-click on ODReview.app, and log how long each start step takes.
**Architecture:** A new light module `nkreview/qt/splash.py`, a copy of ErysReview's, imports only Qt, i18n, theme and style. `__main__` shows the picture before the heavy `qt.app` import and hands it to `main(splash)`. MainWindow switches it to "study" while the last study opens, then closes it.
**Tech Stack:** PySide6 QSplashScreen.
**Spec:** docs/superpowers/specs/2026-12-10-startfenster-design.md

## Global Constraints
- Colours come only from `theme.palette`, following the system light/dark mode. Text goes through `tr()` with German entries.
- If the start picture fails, the start must still go on (wrap it in try/except).
- The window must never stay black: call `repaint()` after every step.

## Review Focus
- No study is remembered, so the study chooser opens. The picture must close first, or it covers the chooser.
- The picture breaks (no screen, missing icon). The app still starts without it.

---

### Task 1: splash.py + wiring
**Files:** Create `nkreview/qt/splash.py`. Modify `nkreview/__main__.py`, `nkreview/qt/app.py` (`main`, `MainWindow.__init__/_startup`, `unhide_qt_plugins` moves into splash.py and is re-exported), `nkreview/i18n.py`. Test: `tests/test_splash.py`.
**Interfaces:**
- `show() -> Splash`
- `Splash.step(key: str) -> None`, with key in `"loading" | "study" | "window"`
- `T0: float`, the monotonic time when `__main__` started
- `main(splash=None) -> int`
- `MainWindow(study=None, splash=None)`

- [ ] Test: `test_splash_shows_steps_and_closes_with_window`. `show()` returns a visible Splash. After `step("study")` its pixmap is not null. Starting a MainWindow with `splash=` hides it.
- [ ] Test: `test_splash_closes_before_study_chooser`. No remembered study: the splash is hidden when `choose_study` is called.
- [ ] Implement, then run `tests/test_splash.py` and the full suite.
- [ ] Check the light and dark picture by grabbing it into a PNG.
