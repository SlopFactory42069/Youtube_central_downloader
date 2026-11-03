# Central Downloader

A modern, dark-themed desktop GUI for [yt-dlp](https://github.com/yt-dlp/yt-dlp).

Configure hundreds of options through tabs instead of remembering flags, run two-pass short/long downloads, update file dates from YouTube upload metadata, rebuild download archives, and save reusable profiles.

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

---

## Features

- **Full yt-dlp coverage** — Format, Network & Auth, Filters, Output, and Misc tabs expose the most useful options with sensible defaults and dropdown suggestions
- **Two-pass mode** — download short videos at higher quality and long videos at a lighter setting in one click (great for mixed playlists / channels)
- **Presets** — Original (480p/360p), Best quality MP4, Audio MP3, Archive-style, Gentle (rate-limited)
- **Profiles** — save and load complete configurations as JSON
- **Live log** — colour-coded output with progress bar
- **Tools**
  - Update local file dates to the real YouTube upload date
  - Rebuild `archive.txt` from a folder of already-downloaded videos
  - List formats for a URL
  - Update yt-dlp itself
- **Dark / light theme** and zoomable text
- **Copy command** — generate the exact `yt-dlp` command line without running it

---

## Requirements

| Dependency | Purpose |
|------------|---------|
| **Python 3.9+** | Runs the GUI (uses only the standard library + Tkinter) |
| **yt-dlp** | The actual downloader — must be on your `PATH` |
| **ffmpeg** (recommended) | Merging, remuxing, thumbnail embedding, audio extraction |
| **Tkinter** | Usually bundled with Python; on some Linux distros install `python3-tk` |

No extra pip packages are required for the GUI itself.

---

## Quick start

```bash
# 1. Clone or download
git clone https://github.com/YOUR_USERNAME/central-downloader.git
cd central-downloader

# 2. Make sure yt-dlp is installed
pip install -U yt-dlp
# or: winget / brew / apt / etc.

# 3. (Linux only, if missing) install Tk
# Debian/Ubuntu/Mint:
sudo apt install python3-tk
# Fedora:
sudo dnf install python3-tkinter

# 4. Run
python3 CentralDownloaderGUI.py
```

On Windows you can also double-click the `.py` file if Python is associated with it.

---

## Usage overview

### Download tab
- Paste URLs or video IDs (one per line), **or** point to an IDs file (`-a`)
- Enable **Two-pass short/long mode** to apply different format selectors based on duration
- Set the duration threshold, short/long formats, optional channel filter, and how many times to repeat the whole job

### Other tabs
Every option shows the corresponding yt-dlp flag when you hover.  
Common values are available as dropdowns (quality presets, SponsorBlock categories, rate limits, output templates, etc.).

### Raw args
Anything you type here is appended as-is (shell-style quoting) so you can use brand-new or rarely-used flags without waiting for a GUI update.

### Tools menu / Tools tab
- **Update file dates…** — walks a folder, finds `[VIDEO_ID]` in filenames, queries YouTube for the real upload date, and sets the filesystem timestamps (with a metadata cache so re-runs are fast)
- **Add folder to archive…** — scans a folder of `.mp4` files and writes a yt-dlp-compatible `archive.txt`
- **List formats** / **Update yt-dlp**

---

## Two-pass mode explained

When the checkbox is enabled the GUI builds **two** commands:

1. First pass: videos whose duration is ≤ threshold → short format (default 480p MP4)
2. Second pass: videos whose duration is ≥ threshold → long format (default 360p MP4)

You can reverse the order, limit to a single channel ID, and repeat the whole sequence N times.  
The Format-tab selector is ignored while two-pass is active (the short/long fields control quality instead).

This is especially useful for channels that mix Shorts and long-form content.

---

## Profiles & presets

**File → Save / Load profile…** stores every checkbox, text field, the URL box, and the raw-args pane into a JSON file.

**Presets** menu applies common starting points instantly (they reset the form first, then apply the changes).

---

## FAQ

**Q: The window doesn’t open / “No module named tkinter”**  
A: Install the Tk bindings for your Python. On Debian/Ubuntu/Mint: `sudo apt install python3-tk`. On Fedora: `sudo dnf install python3-tkinter`. On macOS the official Python.org installer already includes it.

**Q: “yt-dlp not found in PATH”**  
A: Install it (`pip install -U yt-dlp`) and make sure the install location is on your system `PATH`. Restart the GUI after installing.

**Q: Downloads fail with “ffmpeg not found”**  
A: Install ffmpeg and ensure it is on `PATH`, or set the “FFmpeg location” field under the Misc tab.

**Q: Cookies / age-restricted / members-only videos**  
A: Use the “Cookies from browser” dropdown (or point to a cookies file). Make sure the browser is closed or the cookie database is readable.

**Q: Can I run this headless / on a server?**  
A: No — it is a Tkinter GUI. For headless use, copy the generated command (Copy command button) and run it in a terminal or cron job.

**Q: Where is the date-updater cache stored?**  
A: Next to the script: `yt_metadata_cache.json`. Delete it if you want a fresh fetch.

**Q: Does two-pass download the same video twice?**  
A: Only if the video matches both duration filters (i.e. exactly at the threshold). Use a download archive (`--download-archive`) to skip already-downloaded IDs safely.

---

## Potential issues & troubleshooting

| Symptom | Likely cause / fix |
|---------|--------------------|
| GUI freezes while downloading | Normal — the log updates live; the UI thread stays responsive. Use **Stop** if needed. |
| Progress bar stays at 0 % | Some extractors don’t emit the classic `[download] xx%` line. The job is still running; watch the log. |
| “CreateProcess” / window flash on Windows | The GUI launches yt-dlp with `CREATE_NO_WINDOW` so console windows don’t pop up. |
| Date updater skips files | Filenames must contain a YouTube ID in square brackets, e.g. `Title [dQw4w9WgXcQ].mp4`. |
| Archive builder finds 0 IDs | Same requirement — the ID must be the last `[...]` before the extension. |
| High CPU while updating dates | The tool uses 8 worker threads and a local cache. Subsequent runs on the same folder are much faster. |
| Theme looks broken after zoom | Restart the app; some Tk theme engines need a full rebuild after large font changes. |

---

## Command-line equivalent

Everything the GUI does is just yt-dlp under the hood.  
Click **Copy command** to see the exact invocation(s) that will be run — useful for debugging or for moving a job to another machine.

---

## Development notes

- Single-file design on purpose — easy to drop onto any machine.
- Pure standard library + Tkinter; no extra GUI frameworks.
- Download jobs run in a background thread so the UI never freezes.
- The date-updater and archive builder are also background jobs with live log output.

---

## License

MIT — see [LICENSE](LICENSE).

---

## Acknowledgements

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — the engine that does all the real work
- Tkinter / ttk for the cross-platform UI
