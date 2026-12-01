# OpenOSC Theme Maker v1.0

Desktop application for creating and editing **theme.json** files used by the [OpenOSC](https://github.com/bve/OpenOSC) firmware on **Zoyi ZT-703S** and **ZT-706S** multimeters / oscilloscopes.

## Features

- Select device (ZT-706S / ZT-703S)
- Live preview of Oscilloscope, Multimeter or Generator screens
- Full palette editor (background, foreground, accent, grid, CH1/CH2, panel, muted, generator, math, reference, cursor)
- Layout presets: Cards, Compact, Legacy
- Built-in colour schemes: Default (Dark), High Contrast, Amber, Daylight
- Generates firmware-compatible `theme.json` (schema 1)
- Copy JSON to clipboard or save to disk
- Load an existing `theme.json` for further editing

## Requirements (to run from source)

- Python 3.8 or newer (Windows 7 requires ≤ 3.8.x; Windows 10/11 any recent 3.x)
- Pillow (`pip install Pillow`)
- tkinter (usually included with the official Windows Python installer)

```bash
pip install -r requirements.txt
python theme_maker.py
```

## Building a standalone Windows EXE

On a Windows machine (recommended: Windows 10):

```bash
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --onefile --windowed --name "OpenOSC Theme Maker" theme_maker.py
```

The executable will appear in the `dist` folder:

```
dist/OpenOSC Theme Maker.exe
```

You can copy that single file anywhere. It runs on Windows 7 (with the Universal C Runtime) and Windows 10/11 without installing Python.

Alternatively double-click `build_windows.bat` after installing the requirements.

## Applying the theme on the device

1. Export / save the generated `theme.json`.
2. Connect the instrument via USB – it mounts as a mass-storage drive.
3. Copy the file to:

   ```
   openosc/UI/theme.json
   ```

   (create the `openosc` and `UI` folders if they are missing).

4. Safely eject the drive.
5. On the device, open the Settings menu and apply / reload the theme, or simply power-cycle the instrument.

**Tip:** keep a backup of the original `theme.json` before overwriting.

## File format notes

The generated JSON follows the same structure that the OpenOSC firmware (`ThemeJson::encode`) produces:

- Top-level keys: `schema`, `palette_revision`, `layout`, `plot`, `colors`, `scope`, `multimeter`, `generator`
- Colours are written as `#RRGGBB`
- Element geometry / visibility / font size are only written when they differ from the stock defaults of the chosen layout (keeps the file compact)

## License

This tool is provided as a companion utility for the open-source OpenOSC project.  
Use and modify freely.
