# AGENTS.md

## Project

Single-file PySide6 overlay (`main.py`): a **Wubi 86 字根 (root) keyboard** that highlights pressed keys and renders each key's roots. It is not Ziranma/double-pinyin.

Root data lives in `assets/roots-table.tsv` (encoded as PUA codepoints) and is drawn with the private font `assets/WubiUnits.ttf`. Both assets are required at runtime.

## Run

- Python 3.13 via `uv` (`.python-version`, `requires-python >=3.13`). Dependencies (`pyside6`, `pynput`) are declared in `pyproject.toml`, pinned in `uv.lock`, and already installed in `.venv` — no `uv add` needed.
- From the repo root: `uv sync` (if needed), then `uv run main.py`. `run.bat` uses `cd /d "%~dp0"` so it works from any directory.
- Packaging: `build.bat` (auto-locates, runs `uv run pyinstaller --noconfirm main.spec`, then copies `LICENSE`, `THIRD_PARTY_NOTICES.md`, `licenses/` next to `main.exe`); output `dist/main/main.exe`. Third-party license texts live in `licenses/` and must ship with the exe.
- No tests, linter, or CI configs. Verify changes with a manual GUI launch.

## Editing root data

- `assets/roots-table.tsv`: lines look like `G〈11〉\t...`; columns are 分区 / 笔画 / 键名字根 / 基本字根 / 扩充字根 / 识别码. Only 键名字根 and 基本字根 are drawn. Backticks wrap glyphs and `<br>` separates lines. `load_key_data` matches `^([A-Z])〈(\d{2})〉\t(.*)$`; `Z` is injected as the 万能键.
- Glyphs are PUA codepoints rendered only by `WubiUnits.ttf`, so new glyphs need font coverage. A missing font shows an error dialog and exits 1.

## Gotchas

- The window is frameless, click-through (`WindowTransparentForInput`), and always on top. Exit via the tray menu "退出"; Alt+F shows/hides. Click-through means it cannot be grabbed with the mouse.
- Single instance uses `LOCK_PATH`, a PID-containing lock file in the temp dir (`wubi-virtual-keyboard-<user>.lock`), not a socket port. A second launch shows an "already running" dialog and exits 1; stale locks from dead PIDs are removed automatically. Release happens on `aboutToQuit` and after `app.exec()` / early font-load failure.
- UI knobs are constants at the top of `main.py`: `KEYBOARD_SCALE`, `BACKGROUND_OPACITY`, `FONT_OPACITY`, `KEYBOARD_ROWS`/`ROW_OFFSETS`, `LEVEL1_CODES`, `ZONE_STYLES`, and `TOGGLE_HOTKEY` (pynput syntax, e.g. `<alt>+f`; an invalid value raises `ValueError` at startup). At startup `load_user_config()` reads `config.json` next to `sys.executable` (frozen) or `main.py` (source), auto-creating it with defaults on first run; it overrides only the four numeric/hotkey knobs above and is loaded before `acquire_lock()`. Keep user config out of PyInstaller `datas` — it is not in `_MEIPASS`.
- `KeyboardListener` runs pynput in a `QThread` and emits Qt signals; do widget updates on the main thread through those signals.
- `resource_path` resolves assets relative to `main.py` (`__file__`), not the current directory; frozen builds use `sys._MEIPASS`. The tray icon is drawn in code (`make_icon`), so there is no external icon file to go missing.
