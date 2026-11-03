# Contributing

Thanks for your interest!

This project is intentionally a **single-file** Tkinter application so it remains trivial to drop onto any machine. Please keep that design goal in mind.

## Ways to help

- Bug reports and feature ideas (open an issue)
- Pull requests that fix bugs or improve reliability
- Documentation improvements (README, comments, etc.)
- Testing on different platforms and yt-dlp versions

## Pull request guidelines

1. Keep changes focused and easy to review.
2. Prefer pure standard-library solutions when possible.
3. If you add an optional dependency, document it in `requirements.txt` and the README.
4. Test the main paths:
   - Single URL download
   - Two-pass short/long mode
   - Profile save / load
   - Date updater (dry-run + real)
   - Archive builder
5. Do not commit cache files, downloaded media, or personal profiles.

## Code style

- Follow the existing style in the file (compact, readable, self-contained).
- Avoid introducing heavy GUI frameworks (no PyQt, no custom web UI, etc.).
- New options should be added to the `SPEC` list so they automatically appear in the correct tab.

## Development tips

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -U yt-dlp
python3 CentralDownloaderGUI.py
```

Use a short test playlist or a single video while iterating so runs stay fast.
