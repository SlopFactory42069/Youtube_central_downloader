#!/usr/bin/env python3
"""CentralDownloader GUI - yt-dlp front-end + YouTube date updater + archive builder."""

import os, re, sys, json, shlex, time, queue, platform, threading, subprocess
import tkinter as tk
import tkinter.font as tkf
from tkinter import ttk, filedialog, messagebox
from tkinter.scrolledtext import ScrolledText
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

FMT_SHORT = 'bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best'
FMT_LONG = 'bestvideo[height<=360][ext=mp4]+bestaudio[ext=m4a]/best'
BROWSERS = ["", "firefox", "chrome", "chromium", "edge", "brave", "opera", "vivaldi", "safari"]
CACHE_FILE = Path(__file__).resolve().parent / "yt_metadata_cache.json"

QUALITY = {
    "Best available": "bv*+ba/b",
    "Best MP4 (h264 + aac)": "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b",
    **{f"Up to {h}p": f"bv*[height<={h}]+ba/b[height<={h}]" for h in (2160, 1440, 1080, 720, 480, 360, 240)},
    "Original: 480p MP4 (short)": FMT_SHORT,
    "Original: 360p MP4 (long)": FMT_LONG,
    "Audio only (best)": "ba/b",
    "Worst available": "worst",
}
SB = ["all", "sponsor", "sponsor,selfpromo", "sponsor,intro,outro,selfpromo,interaction"]
# keys whose free-text entry becomes an editable dropdown with common values
CHOICES = {
    "sort": ["res:1080", "res:720", "res,ext", "res:1080,fps", "+size,+br", "codec:h264,res,acodec:m4a"],
    "aq": ["0", "2", "5", "9", "128K", "192K", "256K", "320K"],
    "sublangs": ["en", "en.*", "all", "en,de", "en,es,fr", "all,-live_chat"],
    "sbremove": SB, "sbmark": SB,
    "rate": ["500K", "1M", "2M", "5M", "10M", "50M"],
    "retries": ["infinite", "3", "5", "10", "20"], "fretries": ["infinite", "3", "10", "20"],
    "conc": ["2", "4", "8", "16"],
    "sleepi": ["1", "3", "5", "10", "30"], "sleepm": ["5", "10", "30", "60"], "sleepr": ["0.5", "1", "2", "5"],
    "timeout": ["10", "20", "30", "60"],
    "geo": ["US", "GB", "DE", "FR", "CA", "JP", "AU"],
    "ua": ["Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0",
           "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
           "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"],
    "items": ["1", "1:5", "1-10", "1,3,5", "-1", "::2"],
    "maxdl": ["1", "5", "10", "25", "50", "100"],
    "minsz": ["1M", "10M", "50M", "100M"], "maxsz": ["100M", "500M", "1G", "2G", "5G"],
    "age": ["0", "13", "16", "18"],
    "after": ["today-1day", "today-1week", "today-1month", "today-1year"],
    "before": ["today-1week", "today-1month", "today-1year"],
    "trim": ["80", "120", "150", "200"],
    "output": ["%(title)s [%(id)s].%(ext)s", "%(uploader)s/%(title)s [%(id)s].%(ext)s",
               "%(upload_date)s - %(title)s [%(id)s].%(ext)s",
               "%(playlist)s/%(playlist_index)03d - %(title)s [%(id)s].%(ext)s",
               "%(channel)s/%(upload_date>%Y)s/%(title)s [%(id)s].%(ext)s"],
    "extractor": ["youtube:player_client=web", "youtube:player_client=android", "youtube:player_client=tv",
                  "youtube:player_skip=webpage", "youtube:lang=en"],
    "print": ["title", "id", "url", "filename", "duration", "upload_date"],
    "match": ["!is_live", "!is_live & !was_live", "duration > 60", "view_count > 1000", "like_count > 100",
              "availability = public", "original_url!*=/shorts/"],
    "ppargs": ["ffmpeg:-c:v libx264 -crf 23", "ffmpeg:-c:a aac -b:a 192k", "ffmpeg:-threads 4"],
    "dlargs": ["aria2c:-x 16 -k 1M", "ffmpeg:-threads 4"],
}
DL_CH = {"thr": ["300", "600", "900", "1200", "1500", "1800", "3600"], "fshort": list(QUALITY), "flong": list(QUALITY),
         "repeat": ["1", "2", "3", "5", "10", "25", "50", "100"]}
QUALITY_KEYS = ("format", "fshort", "flong")
FILE_KEYS = {"cookiefile": "file", "paths": "dir", "ffloc": "file", "archive": "save"}

# kind: e=entry, c=checkbox, b=combobox  |  (tab, key, label, kind, flag, default, choices)
SPEC = [
    ("Format", "format", "Format selector", "e", "-f", "", None),
    ("Format", "sort", "Format sort", "e", "-S", "", None),
    ("Format", "merge", "Merge container", "b", "--merge-output-format", "mp4", ["", "mp4", "mkv", "webm", "mov", "avi"]),
    ("Format", "remux", "Remux video to", "b", "--remux-video", "", ["", "mp4", "mkv", "webm", "mov", "avi"]),
    ("Format", "recode", "Recode video to", "b", "--recode-video", "", ["", "mp4", "mkv", "webm", "mov", "avi"]),
    ("Format", "afmt", "Audio format", "b", "--audio-format", "", ["", "best", "mp3", "m4a", "opus", "flac", "wav", "aac", "vorbis"]),
    ("Format", "aq", "Audio quality (0-10 / kbps)", "e", "--audio-quality", "", None),
    ("Format", "sublangs", "Subtitle languages", "e", "--sub-langs", "", None),
    ("Format", "convsubs", "Convert subs to", "b", "--convert-subs", "", ["", "srt", "ass", "vtt", "lrc"]),
    ("Format", "convthumb", "Convert thumbnails", "b", "--convert-thumbnails", "jpg", ["", "jpg", "png", "webp"]),
    ("Format", "sbremove", "SponsorBlock remove", "e", "--sponsorblock-remove", "", None),
    ("Format", "sbmark", "SponsorBlock mark", "e", "--sponsorblock-mark", "", None),
    ("Format", "audio", "Extract audio only (-x)", "c", "-x", False, None),
    ("Format", "thumb", "Write thumbnail", "c", "--write-thumbnail", True, None),
    ("Format", "embthumb", "Embed thumbnail", "c", "--embed-thumbnail", False, None),
    ("Format", "embmeta", "Embed metadata", "c", "--embed-metadata", False, None),
    ("Format", "embchap", "Embed chapters", "c", "--embed-chapters", False, None),
    ("Format", "subs", "Write subtitles", "c", "--write-subs", False, None),
    ("Format", "autosubs", "Write auto-subs", "c", "--write-auto-subs", False, None),
    ("Format", "embsubs", "Embed subtitles", "c", "--embed-subs", False, None),
    ("Format", "splitch", "Split by chapters", "c", "--split-chapters", False, None),
    ("Format", "keepvid", "Keep video (-k)", "c", "-k", False, None),
    ("Network & Auth", "cookies", "Cookies from browser", "b", "--cookies-from-browser", "firefox", BROWSERS),
    ("Network & Auth", "cookiefile", "Cookies file", "e", "--cookies", "", None),
    ("Network & Auth", "proxy", "Proxy", "e", "--proxy", "", None),
    ("Network & Auth", "rate", "Limit rate (e.g. 2M)", "e", "--limit-rate", "", None),
    ("Network & Auth", "retries", "Retries", "e", "--retries", "infinite", None),
    ("Network & Auth", "fretries", "Fragment retries", "e", "--fragment-retries", "", None),
    ("Network & Auth", "conc", "Concurrent fragments", "e", "-N", "", None),
    ("Network & Auth", "sleepi", "Sleep interval (s)", "e", "--sleep-interval", "", None),
    ("Network & Auth", "sleepm", "Max sleep interval (s)", "e", "--max-sleep-interval", "", None),
    ("Network & Auth", "sleepr", "Sleep between requests", "e", "--sleep-requests", "", None),
    ("Network & Auth", "timeout", "Socket timeout", "e", "--socket-timeout", "", None),
    ("Network & Auth", "srcaddr", "Source address", "e", "--source-address", "", None),
    ("Network & Auth", "ua", "User agent", "e", "--user-agent", "", None),
    ("Network & Auth", "referer", "Referer", "e", "--referer", "", None),
    ("Network & Auth", "user", "Username", "e", "--username", "", None),
    ("Network & Auth", "pwd", "Password", "e", "--password", "", None),
    ("Network & Auth", "twofa", "2FA code", "e", "--twofactor", "", None),
    ("Network & Auth", "jsrt", "JS runtime", "b", "--js-runtimes", "deno", ["", "deno", "node", "bun", "quickjs"]),
    ("Network & Auth", "geo", "Geo-bypass country", "e", "--geo-bypass-country", "", None),
    ("Network & Auth", "ipv4", "Force IPv4", "c", "-4", False, None),
    ("Network & Auth", "ipv6", "Force IPv6", "c", "-6", False, None),
    ("Network & Auth", "nocert", "No certificate check", "c", "--no-check-certificates", False, None),
    ("Filters", "match", "Match filter (extra)", "e", "--match-filter", "", None),
    ("Filters", "after", "Uploaded after (YYYYMMDD)", "e", "--dateafter", "", None),
    ("Filters", "before", "Uploaded before (YYYYMMDD)", "e", "--datebefore", "", None),
    ("Filters", "items", "Playlist items (-I)", "e", "-I", "", None),
    ("Filters", "maxdl", "Max downloads", "e", "--max-downloads", "", None),
    ("Filters", "minsz", "Min filesize (e.g. 50k)", "e", "--min-filesize", "", None),
    ("Filters", "maxsz", "Max filesize (e.g. 2G)", "e", "--max-filesize", "", None),
    ("Filters", "age", "Age limit", "e", "--age-limit", "", None),
    ("Filters", "regex", "Title regex (--match-title)", "e", "--match-title", "", None),
    ("Filters", "rejt", "Reject title regex", "e", "--reject-title", "", None),
    ("Filters", "noplay", "Single video only (--no-playlist)", "c", "--no-playlist", False, None),
    ("Filters", "yesplay", "Force playlist (--yes-playlist)", "c", "--yes-playlist", False, None),
    ("Filters", "prev", "Reverse playlist", "c", "--playlist-reverse", False, None),
    ("Filters", "rand", "Random playlist order", "c", "--playlist-random", False, None),
    ("Filters", "brkex", "Stop at first archived (--break-on-existing)", "c", "--break-on-existing", False, None),
    ("Filters", "lazy", "Lazy playlist", "c", "--lazy-playlist", False, None),
    ("Output", "output", "Output template (-o)", "e", "-o", "", None),
    ("Output", "paths", "Download folder (-P)", "e", "-P", "", None),
    ("Output", "archive", "Download archive", "e", "--download-archive", "archive.txt", None),
    ("Output", "trim", "Trim filenames", "e", "--trim-filenames", "", None),
    ("Output", "restrict", "Restrict filenames", "c", "--restrict-filenames", False, None),
    ("Output", "winfn", "Windows-safe filenames", "c", "--windows-filenames", False, None),
    ("Output", "nooverw", "Never overwrite", "c", "--no-overwrites", False, None),
    ("Output", "forceow", "Force overwrite", "c", "--force-overwrites", False, None),
    ("Output", "nomtime", "Don't use Last-Modified", "c", "--no-mtime", False, None),
    ("Output", "infojson", "Write info JSON", "c", "--write-info-json", False, None),
    ("Output", "desc", "Write description", "c", "--write-description", False, None),
    ("Output", "comments", "Write comments", "c", "--write-comments", False, None),
    ("Output", "nopart", "No .part files", "c", "--no-part", False, None),
    ("Output", "noresume", "Don't resume (--no-continue)", "c", "--no-continue", False, None),
    ("Misc", "extractor", "Extractor args", "e", "--extractor-args", "", None),
    ("Misc", "dl", "External downloader", "b", "--downloader", "", ["", "aria2c", "ffmpeg", "curl", "wget", "native"]),
    ("Misc", "dlargs", "Downloader args", "e", "--downloader-args", "", None),
    ("Misc", "ppargs", "Postprocessor args", "e", "--postprocessor-args", "", None),
    ("Misc", "exec", "Run after download (--exec)", "e", "--exec", "", None),
    ("Misc", "print", "Print field (-O)", "e", "-O", "", None),
    ("Misc", "ffloc", "FFmpeg location", "e", "--ffmpeg-location", "", None),
    ("Misc", "verbose", "Verbose (-v)", "c", "-v", False, None),
    ("Misc", "quiet", "Quiet (-q)", "c", "-q", False, None),
    ("Misc", "nowarn", "No warnings", "c", "--no-warnings", False, None),
    ("Misc", "ignerr", "Ignore errors (-i)", "c", "-i", False, None),
    ("Misc", "sim", "Simulate only (-s)", "c", "-s", False, None),
    ("Misc", "listf", "List formats (-F)", "c", "-F", False, None),
    ("Misc", "nocache", "No cache dir", "c", "--no-cache-dir", False, None),
    ("Misc", "ccache", "Remove cache dir first", "c", "--rm-cache-dir", False, None),
    ("Misc", "update", "Check for update first (-U)", "c", "-U", False, None),
]
TABS = ["Download"] + list(dict.fromkeys(s[0] for s in SPEC)) + ["Raw args", "Tools"]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Central Downloader")
        self.geometry("1120x860"); self.minsize(900, 600)
        self.fnt = tkf.Font(family="Segoe UI", size=10); self.lfnt = tkf.Font(family="Consolas", size=10)
        self.dark = tk.BooleanVar(value=True)
        self.style = ttk.Style(self); self.style.theme_use("clam")
        self.q = queue.Queue()
        self.proc = None
        self.stop_flag = False
        self.v = {}
        self.build_menu()
        self.build_ui()
        self.apply_theme()
        self.after(100, self.pump)

    # ---------------- UI ----------------
    def build_menu(self):
        m = tk.Menu(self)
        f = tk.Menu(m, tearoff=0)
        f.add_command(label="Save profile...", command=self.save_profile)
        f.add_command(label="Load profile...", command=self.load_profile)
        f.add_separator()
        f.add_command(label="Quit", command=self.destroy)
        m.add_cascade(label="File", menu=f)
        p = tk.Menu(m, tearoff=0)
        p.add_command(label="Original (480p short / 360p long, cookies)", command=lambda: self.preset({}))
        p.add_command(label="Best quality MP4", command=lambda: self.preset({"two": False, "format": "bv*+ba/b", "merge": "mp4"}))
        p.add_command(label="Audio MP3", command=lambda: self.preset({"two": False, "audio": True, "afmt": "mp3", "aq": "0", "embthumb": True, "embmeta": True}))
        p.add_command(label="Archive-style (info json + subs + thumbs)", command=lambda: self.preset({"two": False, "infojson": True, "subs": True, "autosubs": True, "embmeta": True}))
        p.add_command(label="Gentle (sleeps + rate limit)", command=lambda: self.preset({"sleepi": "3", "sleepm": "8", "rate": "2M"}))
        m.add_cascade(label="Presets", menu=p)
        t = tk.Menu(m, tearoff=0)
        t.add_command(label="Update yt-dlp (-U)", command=lambda: self.run_thread(lambda: self.run_cmd(["yt-dlp", "-U"])))
        t.add_command(label="List formats for URL", command=self.list_formats)
        t.add_command(label="Update file dates...", command=self.update_dates_dialog)
        t.add_command(label="Add folder to archive...", command=self.archive_dialog)
        t.add_command(label="List extractors", command=lambda: self.run_thread(lambda: self.run_cmd(["yt-dlp", "--list-extractors"])))
        m.add_cascade(label="Tools", menu=t)
        vm = tk.Menu(m, tearoff=0)
        vm.add_checkbutton(label="Dark mode", variable=self.dark, command=self.apply_theme)
        vm.add_command(label="Larger text", command=lambda: self.zoom(1))
        vm.add_command(label="Smaller text", command=lambda: self.zoom(-1))
        m.add_cascade(label="View", menu=vm)
        self.config(menu=m)

    def build_ui(self):
        self.hint_var = tk.StringVar()
        top = ttk.Frame(self); top.pack(fill="both", expand=True, padx=14, pady=12)
        self.nb = ttk.Notebook(top); self.nb.pack(fill="x")
        frames = {}
        for name in TABS:
            fr = ttk.Frame(self.nb, padding=8); self.nb.add(fr, text=name); frames[name] = fr
            fr.columnconfigure(1, weight=1); fr.columnconfigure(3, weight=1)
        counts = {}
        for tab, key, label, kind, flag, d, ch in SPEC:
            fr = frames[tab]; i = counts.get(tab, 0); counts[tab] = i + 1
            r, c = i // 2, (i % 2) * 2
            ch = list(QUALITY) if key == "format" else CHOICES.get(key, ch)
            hint = lambda e, t=flag: self.hint_var.set(f"yt-dlp flag: {t}")
            if kind == "c":
                var = tk.BooleanVar(value=d)
                w = ttk.Checkbutton(fr, text=label, variable=var)
                w.grid(row=r, column=c, columnspan=2, sticky="w", padx=8, pady=5)
            else:
                var = tk.StringVar(value=d)
                w = ttk.Label(fr, text=label)
                w.grid(row=r, column=c, sticky="w", padx=8, pady=5)
                self.field(fr, var, ch, key).grid(row=r, column=c + 1, sticky="ew", padx=8, pady=5)
            w.bind("<Enter>", hint); w.bind("<Leave>", lambda e: self.hint_var.set(""))
            self.v[key] = var
        self.build_download(frames["Download"])
        raw = frames["Raw args"]
        ttk.Label(raw, text="Extra yt-dlp arguments, appended as-is (shell-style quoting):").pack(anchor="w")
        self.raw = ScrolledText(raw, height=6); self.raw.pack(fill="x", pady=4)
        self.build_tools(frames["Tools"])

        bar = ttk.Frame(top); bar.pack(fill="x", pady=6)
        self.go = ttk.Button(bar, text="▶  Start", style="Accent.TButton", command=self.start); self.go.pack(side="left")
        self.stop = ttk.Button(bar, text="■ Stop", command=self.stop_run, state="disabled"); self.stop.pack(side="left", padx=4)
        ttk.Button(bar, text="Copy command", command=self.copy_cmd).pack(side="left")
        ttk.Button(bar, text="Clear log", command=lambda: self.log_w.delete("1.0", "end")).pack(side="left", padx=4)
        self.status = ttk.Label(bar, text="Idle"); self.status.pack(side="right")
        self.prog = ttk.Progressbar(bar, length=170, maximum=100); self.prog.pack(side="right", padx=10)
        ttk.Label(bar, textvariable=self.hint_var, style="Muted.TLabel").pack(side="left", padx=14)
        self.log_w = ScrolledText(top, relief="flat", bd=0, padx=8, pady=6)
        self.log_w.pack(fill="both", expand=True)

    def build_download(self, fr):
        s = self.v
        s["source"] = tk.StringVar(value="urls"); s["idsfile"] = tk.StringVar(value="ids.txt")
        s["two"] = tk.BooleanVar(value=True); s["thr"] = tk.StringVar(value="1500")
        s["fshort"] = tk.StringVar(value=FMT_SHORT); s["flong"] = tk.StringVar(value=FMT_LONG)
        s["order"] = tk.StringVar(value="Short first"); s["chan"] = tk.StringVar(); s["repeat"] = tk.StringVar(value="1")
        ttk.Radiobutton(fr, text="URLs / IDs (one per line):", variable=s["source"], value="urls").grid(row=0, column=0, sticky="nw")
        self.urls = ScrolledText(fr, height=5); self.urls.grid(row=0, column=1, columnspan=3, sticky="ew", pady=2)
        ttk.Radiobutton(fr, text="IDs file (-a):", variable=s["source"], value="ids").grid(row=1, column=0, sticky="w")
        ttk.Entry(fr, textvariable=s["idsfile"]).grid(row=1, column=1, columnspan=2, sticky="ew")
        ttk.Button(fr, text="Browse", command=lambda: s["idsfile"].set(filedialog.askopenfilename() or s["idsfile"].get())).grid(row=1, column=3, sticky="w")
        ttk.Checkbutton(fr, text="Two-pass short/long mode (uses the formats below, ignores Format tab selector)", variable=s["two"]).grid(row=2, column=0, columnspan=4, sticky="w", pady=(8, 2))
        rows = [("Duration threshold (s)", "thr"), ("Short format", "fshort"), ("Long format", "flong"), ("Only channel ID (blank = any)", "chan"), ("Repeat all passes N times", "repeat")]
        for i, (lbl, k) in enumerate(rows):
            ttk.Label(fr, text=lbl).grid(row=3 + i, column=0, sticky="w")
            self.field(fr, s[k], DL_CH.get(k), k).grid(row=3 + i, column=1, columnspan=3, sticky="ew", pady=3)
        ttk.Label(fr, text="Order").grid(row=8, column=0, sticky="w")
        ttk.Combobox(fr, textvariable=s["order"], values=["Short first", "Long first"], state="readonly").grid(row=8, column=1, sticky="w")

    def build_tools(self, fr):
        for txt, cmd in [("Update file dates to YouTube upload date...", self.update_dates_dialog),
                         ("Rebuild archive.txt from a folder of videos...", self.archive_dialog),
                         ("List formats for a URL", self.list_formats),
                         ("Update yt-dlp", lambda: self.run_thread(lambda: self.run_cmd(["yt-dlp", "-U"])))]:
            ttk.Button(fr, text=txt, command=cmd).pack(anchor="w", pady=3)

    # ---------------- widgets / theme ----------------
    def field(self, parent, var, ch, key):
        f = ttk.Frame(parent); f.columnconfigure(0, weight=1)
        if ch:
            w = ttk.Combobox(f, textvariable=var, values=ch)
            if key in QUALITY_KEYS:
                w.bind("<<ComboboxSelected>>", lambda e: var.set(QUALITY.get(var.get(), var.get())))
        else:
            w = ttk.Entry(f, textvariable=var)
        w.grid(row=0, column=0, sticky="ew")
        if key in FILE_KEYS:
            ttk.Button(f, text="…", width=3, command=lambda: self.browse(var, FILE_KEYS[key])).grid(row=0, column=1, padx=(4, 0))
        return f

    def browse(self, var, mode):
        if mode == "dir": p = filedialog.askdirectory()
        elif mode == "save": p = filedialog.asksaveasfilename(initialfile=var.get() or "archive.txt")
        else: p = filedialog.askopenfilename()
        if p: var.set(p)

    def zoom(self, d):
        n = max(8, min(18, self.fnt.cget("size") + d))
        self.fnt.configure(size=n); self.lfnt.configure(size=n)

    def apply_theme(self):
        C = (dict(bg="#1b1d27", card="#242736", fg="#e8e9f0", mute="#9094a8", acc="#6c8cff", field="#2d3144", line="#3a3e55", logbg="#12131a")
             if self.dark.get() else
             dict(bg="#f2f4f9", card="#e6e9f2", fg="#1d2130", mute="#6a6f84", acc="#3d6df2", field="#ffffff", line="#d3d7e3", logbg="#fbfbfd"))
        s = self.style; self.configure(bg=C["bg"])
        s.configure(".", background=C["bg"], foreground=C["fg"], fieldbackground=C["field"], bordercolor=C["line"],
                    lightcolor=C["bg"], darkcolor=C["bg"], troughcolor=C["card"], focuscolor=C["bg"], font=self.fnt)
        s.configure("Muted.TLabel", foreground=C["mute"])
        for w in ("TCheckbutton", "TRadiobutton"):
            s.configure(w, indicatorbackground=C["field"], indicatorforeground="#ffffff", indicatormargin=(1, 1, 6, 1))
            s.map(w, background=[("active", C["bg"])],
                  indicatorbackground=[("selected", C["acc"]), ("pressed", C["line"]), ("!selected", C["field"])],
                  indicatorforeground=[("selected", "#ffffff"), ("!selected", C["field"])])
        s.configure("TEntry", insertcolor=C["fg"], padding=5)
        s.configure("TCombobox", background=C["field"], arrowcolor=C["fg"], padding=5)
        s.map("TCombobox", fieldbackground=[("readonly", C["field"])], foreground=[("readonly", C["fg"])], background=[("active", C["field"])])
        s.configure("TButton", background=C["field"], padding=(12, 6), borderwidth=0, relief="flat")
        s.map("TButton", background=[("active", C["line"]), ("disabled", C["card"])], foreground=[("disabled", C["mute"])])
        s.configure("Accent.TButton", background=C["acc"], foreground="#ffffff", font=(self.fnt.cget("family"), self.fnt.cget("size"), "bold"))
        s.map("Accent.TButton", background=[("active", C["acc"]), ("disabled", C["line"])], foreground=[("disabled", C["mute"])])
        s.configure("TNotebook", borderwidth=0, tabmargins=(0, 0, 0, 0))
        s.configure("TNotebook.Tab", background=C["card"], foreground=C["mute"], padding=(14, 8), borderwidth=0)
        s.map("TNotebook.Tab", background=[("selected", C["bg"])], foreground=[("selected", C["acc"])])
        s.configure("Horizontal.TProgressbar", background=C["acc"], borderwidth=0)
        s.configure("TScrollbar", background=C["field"], arrowcolor=C["fg"], bordercolor=C["card"])
        for k, v in (("background", C["field"]), ("foreground", C["fg"]), ("selectBackground", C["acc"]), ("font", self.fnt)):
            self.option_add(f"*TCombobox*Listbox.{k}", v)
        for t in (self.log_w, self.urls, self.raw):
            t.config(bg=C["logbg"] if t is self.log_w else C["field"], fg=C["fg"], insertbackground=C["fg"], font=self.lfnt,
                     highlightthickness=1, highlightbackground=C["line"], highlightcolor=C["acc"])
        for tag, col in (("cmd", C["acc"]), ("err", "#ff6b6b"), ("warn", "#e5b34a"), ("ok", "#4cc38a")):
            self.log_w.tag_config(tag, foreground=col)

    # ---------------- command building ----------------
    def opts(self, skip=()):
        a = []
        for tab, key, label, kind, flag, d, ch in SPEC:
            if key in skip: continue
            val = self.v[key].get()
            if kind == "c":
                if val: a.append(flag)
            elif str(val).strip():
                a += [flag, str(val).strip()]
        return a + shlex.split(self.raw.get("1.0", "end").strip() or "")

    def source_args(self):
        if self.v["source"].get() == "ids":
            return ["-a", self.v["idsfile"].get().strip()]
        return self.urls.get("1.0", "end").split()

    def commands(self):
        src = self.source_args()
        if not src: return []
        user_f = self.v["match"].get().strip()
        if not self.v["two"].get():
            return [["yt-dlp"] + self.opts() + src]
        thr, chan = self.v["thr"].get().strip() or "1500", self.v["chan"].get().strip()
        passes = [(self.v["fshort"].get(), f"duration <= {thr}"), (self.v["flong"].get(), f"duration >= {thr}")]
        if self.v["order"].get() == "Long first": passes.reverse()
        cmds = []
        for fmt, dur in passes:
            parts = [p for p in [user_f, f"channel_id = '{chan}'" if chan else "", dur] if p]
            cmds.append(["yt-dlp"] + self.opts(skip=("format", "match")) + ["-f", fmt, "--match-filter", " & ".join(parts)] + src)
        return cmds

    def copy_cmd(self):
        cmds = self.commands()
        self.clipboard_clear(); self.clipboard_append("\n".join(shlex.join(c) for c in cmds))
        self.log(f"[copied {len(cmds)} command(s) to clipboard]")

    # ---------------- running ----------------
    def log(self, s): self.q.put(s)

    def pump(self):
        try:
            while True:
                s = self.q.get_nowait()
                if s == "\0DONE":
                    self.go.config(state="normal"); self.stop.config(state="disabled"); self.status.config(text="Idle")
                    self.prog.stop(); self.prog.config(mode="determinate", value=0)
                else:
                    tag = ("cmd" if s.startswith(">>>") else "err" if s.startswith("[!]") or s.startswith("ERROR")
                           else "warn" if s.startswith("WARNING") else "ok" if s.startswith(("[done", "[dates done", "Done")) else "")
                    self.log_w.insert("end", s + "\n", tag); self.log_w.see("end")
                    m = re.search(r"\[download\]\s+([\d.]+)%", s)
                    if m:
                        self.prog.stop(); self.prog.config(mode="determinate"); self.prog["value"] = float(m.group(1))
        except queue.Empty:
            pass
        self.after(100, self.pump)

    def run_thread(self, fn):
        if self.go["state"] == "disabled": return messagebox.showinfo("Busy", "A job is already running.")
        self.go.config(state="disabled"); self.stop.config(state="normal"); self.status.config(text="Running..."); self.prog.config(mode="indeterminate"); self.prog.start(12)
        self.stop_flag = False
        def wrap():
            try: fn()
            except Exception as e: self.log(f"[!] {e}")
            self.log("\0DONE")
        threading.Thread(target=wrap, daemon=True).start()

    def run_cmd(self, cmd):
        self.log(f"\n>>> {shlex.join(cmd)}\n" + "-" * 60)
        flags = subprocess.CREATE_NO_WINDOW if platform.system() == "Windows" else 0
        try:
            self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                         encoding="utf-8", errors="replace", bufsize=1, creationflags=flags)
        except FileNotFoundError:
            return self.log("[!] yt-dlp not found in PATH.")
        for line in self.proc.stdout: self.log(line.rstrip())
        rc = self.proc.wait()
        if rc: self.log(f"[!] exited with code {rc}")

    def start(self):
        cmds = self.commands()
        if not cmds: return messagebox.showwarning("Nothing to do", "Add URLs/IDs or choose an IDs file.")
        try: n = max(1, int(self.v["repeat"].get() or 1))
        except ValueError: n = 1
        def job():
            for rep in range(n):
                for c in cmds:
                    if self.stop_flag: return self.log("[stopped]")
                    self.run_cmd(c)
            self.log("\n[done]")
        self.run_thread(job)

    def stop_run(self):
        self.stop_flag = True
        if self.proc and self.proc.poll() is None: self.proc.terminate()

    def list_formats(self):
        url = (self.urls.get("1.0", "end").split() or [""])[0]
        if not url: return messagebox.showinfo("List formats", "Put a URL in the Download tab first.")
        c = ["yt-dlp", "-F"] + [x for x in self.opts(skip=("format", "match", "listf", "merge", "afmt")) if x not in ("-x",)]
        self.run_thread(lambda: self.run_cmd(c + [url]))

    # ---------------- profiles / presets ----------------
    def save_profile(self):
        p = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Profile", "*.json")])
        if not p: return
        data = {k: v.get() for k, v in self.v.items()}
        data["_raw"] = self.raw.get("1.0", "end").strip(); data["_urls"] = self.urls.get("1.0", "end").strip()
        Path(p).write_text(json.dumps(data, indent=2), encoding="utf-8")

    def load_profile(self):
        p = filedialog.askopenfilename(filetypes=[("Profile", "*.json")])
        if not p: return
        data = json.loads(Path(p).read_text(encoding="utf-8"))
        for k, val in data.items():
            if k in self.v: self.v[k].set(val)
        self.raw.delete("1.0", "end"); self.raw.insert("1.0", data.get("_raw", ""))
        self.urls.delete("1.0", "end"); self.urls.insert("1.0", data.get("_urls", ""))

    def preset(self, changes):
        for tab, key, label, kind, flag, d, ch in SPEC: self.v[key].set(d)
        self.v["two"].set(True); self.v["thr"].set("1500")
        for k, val in changes.items(): self.v[k].set(val)

    # ---------------- tools: dates + archive ----------------
    def update_dates_dialog(self):
        folder = filedialog.askdirectory(title="Folder with videos")
        if not folder: return
        dry = messagebox.askyesno("Dry run?", "Dry-run only (don't change any files)?")
        self.run_thread(lambda: self.update_dates(Path(folder), dry))

    def update_dates(self, folder, dry):
        cache = {}
        if CACHE_FILE.exists():
            try: cache = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            except Exception: pass
        lock = threading.Lock()
        exts = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v"}
        files = [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in exts and re.search(r"\[([A-Za-z0-9_-]{11})\]", p.name)]
        self.log(f"Found {len(files)} videos with YouTube IDs in {folder}")

        def date_for(vid):
            with lock: c = cache.get(vid)
            if isinstance(c, dict) and c.get("date"):
                try: return datetime.fromisoformat(c["date"][:19])
                except ValueError: pass
            for attempt in range(3):
                if self.stop_flag: return None
                try:
                    r = subprocess.run(["yt-dlp", "--no-cache-dir", "--skip-download", "--dump-single-json", f"https://www.youtube.com/watch?v={vid}"],
                                       capture_output=True, text=True, check=True, timeout=25)
                    d = json.loads(r.stdout).get("upload_date")
                    dt = datetime.strptime(d, "%Y%m%d")
                    with lock: cache[vid] = {"date": dt.isoformat()}
                    return dt
                except Exception: time.sleep(2)
            return None

        def one(p):
            vid = re.search(r"\[([A-Za-z0-9_-]{11})\]", p.name).group(1)
            dt = date_for(vid)
            if not dt: return f"✗ {p.name}: no date"
            if not dry:
                ts = dt.timestamp(); os.utime(p, (ts, ts))
                if platform.system() == "Windows":
                    try:
                        import win32file, pywintypes
                        h = win32file.CreateFile(str(p), win32file.GENERIC_WRITE, win32file.FILE_SHARE_WRITE, None, win32file.OPEN_EXISTING, 0, None)
                        t = pywintypes.Time(dt); win32file.SetFileTime(h, t, t, t); h.Close()
                    except Exception: pass
            return f"{'→ would set' if dry else '✓'} {dt.date()}  {p.name}"

        with ThreadPoolExecutor(max_workers=8) as ex:
            for res in ex.map(one, files): self.log(res)
        try: CACHE_FILE.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as e: self.log(f"Could not save cache: {e}")
        self.log("[dates done]")

    def archive_dialog(self):
        folder = filedialog.askdirectory(title="Folder with .mp4 files")
        if not folder: return
        out = filedialog.asksaveasfilename(initialfile="archive.txt", title="Write archive to")
        if not out: return
        def job():
            pat = re.compile(r"\[([^\[\]]+)\](?=\.[^.]+$)")
            ids = set()
            for root, _, fs in os.walk(folder):
                for f in fs:
                    if f.lower().endswith(".mp4"):
                        m = pat.search(f)
                        if m: ids.add(f"youtube {m.group(1)}")
                        else: self.log(f"No ID found: {os.path.join(root, f)}")
            Path(out).write_text("\n".join(sorted(ids)), encoding="utf-8")
            self.log(f"Done! Wrote {len(ids)} IDs to {out}")
        self.run_thread(job)


if __name__ == "__main__":
    App().mainloop()
