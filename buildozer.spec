
[app]

android.sdk_path = /usr/local/lib/android/sdk
android.api = 35
android.minapi = 23
android.skip_update = True

title = YouTube Central Downloader
package.name = youtubecentral
package.domain = org.slopfactory

source.dir = .
source.include_exts = py,kv,png,jpg

version = 0.1

requirements = python3,kivy

orientation = portrait
fullscreen = 0

android.permissions = INTERNET

android.archs = arm64-v8a

[buildozer]

log_level = 2
warn_on_root = 1
