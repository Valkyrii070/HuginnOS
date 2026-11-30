# Huginn OS

An Ubuntu-based Linux OS with a desktop of its own: a Wayland compositor written in Rust (on Smithay), a QML shell
and 50+ native apps that share one look. It's built on Ubuntu 26.04 LTS and moves to each new Ubuntu in place.

![The desktop, with the start menu open](docs/screenshots/desktop.jpg)

| | |
|---|---|
| ![The sign-in screen](docs/screenshots/sign-in.jpg) | ![The installer](docs/screenshots/installer.jpg) |
| **Sign-in**: each realm has its own living scene | **Installer**: nine short questions, then it puts itself in place |
| ![The welcome tour](docs/screenshots/welcome-tour.jpg) | ![Software Update](docs/screenshots/software-update.jpg) |
| **Welcome**: a short tour of the dock, the top bar and windows | **Software Update**: Huginn OS updates itself from this repository |
| ![The App Store](docs/screenshots/store.jpg) | ![Settings](docs/screenshots/settings.jpg) |
| **App Store**: Today, Kits and Flathub | **Settings**: light or dark, four realms |
| ![Mail](docs/screenshots/mail.jpg) | ![Calendar](docs/screenshots/calendar.jpg) |
| **Mail** | **Calendar** |
| ![Code](docs/screenshots/code.jpg) | ![Clips](docs/screenshots/clips.jpg) |
| **Code**: an editor with Git, debugging and tasks | **Clips**: video editing on a multi-track timeline |
| ![Easel](docs/screenshots/easel.jpg) | ![Tempo](docs/screenshots/tempo.jpg) |
| **Easel**: painting and design in layers | **Tempo**: music with instruments, loops and a drummer |

The top five are from a real installation in a virtual machine (software drawing, no graphics card); the apps are
shown with their sample content.

## What's in it

- **The desktop.** Huginn's own compositor and shell: a top bar of islands, the dock, the start menu, the Control
  Centre, widgets, notifications, and the boot, sign-in and lock screens. Live wallpapers for four realms, light or
  dark. Qt and GTK apps get Huginn's look and put their menus in the top bar. No KDE or GNOME desktop underneath.
- **Everyday apps.** Files, Mail, Calendar, Contacts, Reminders, Notes, Photos, Music, Media Player, Podcasts, Books,
  Feeds, Messages, Phone, Maps, Weather, Clock, Calculator, Translate, Look Up, Camera, Voice Recorder, Screenshot
  and Games.
- **Office.** Writer, Sheets, Slides and Documents (PDFs and plain text).
- **The pro suite**, taken round by round toward the tools people know: **Code** (Xcode, VS Code), **Clips** (Final
  Cut Pro, DaVinci Resolve), **Tempo** (Logic Pro, Ableton Live) and **Easel** (Photoshop, Illustrator).
- **System.** Settings, App Store (Huginn's kits and Flathub), System Monitor, Disks, Backup, Passwords,
  Authenticator, Privacy Report, Screen Sharing, Machines (virtual machines), Print & Scan, Terminal, Archives,
  Characters, Fonts, Shortcuts and Help.
- **Gaming.** Game Mode (Steam's big-screen interface on gamescope, as on SteamOS), controllers in Settings, game stats,
  settings per game, and the screen kept on while you play.
- **Devices**, for gaming mice and keyboards (Razer) and headsets (Corsair): DPI stages, polling rate, sleep, battery
  in the top bar, and lighting; a headset's noise cancelling, sidetone, voice prompts and mute button. In games, the
  lights can follow a game's own Razer Chroma effects, Counter-Strike 2's and Dota 2's game state, the sound, or the
  keys the game uses.
- **Sound.** Bluetooth audio (SBC, LDAC, aptX, LC3, Opus, and AAC with Ubuntu's media formats), and LHDC built on your
  own computer if you ask for it. Surround speakers with a speaker test, 3D sound for headphones, and Eclipsa Audio
  (IAMF) in Music, Video, Tempo and Clips.
- **Huginn AI.** Off until you turn it on. It runs on your computer (llama.cpp with a Gemma or gpt-oss model) or
  through an online service you choose. Dictation and live captions run on the computer (whisper.cpp).
- **Safe to keep using.** Secure Boot. Installs onto btrfs, with a restore point before every software change and a
  way back from the start-up menu. Updates itself from this repository, and moves to each new Ubuntu without
  reinstalling.
- **Huginn, the browser**, from its own repository ([Valkyrii070/Huginn](https://github.com/Valkyrii070/Huginn)), set
  as the default.

## Where it stands

- Installed and used start to finish in a virtual machine (2026-11-29): Secure Boot, the installer, sign-in, all
  52 apps, and Huginn OS updating itself.
- Earlier builds have run on a desktop PC with three screens. This build's test on real hardware is next.
- What hasn't been tried yet is named where each part is described in [docs/notes.md](docs/notes.md).

## Build it

On an Ubuntu 24.04 or 26.04 computer with about 25 GB free:

    sudo scripts/00-host-setup.sh        # once
    sudo scripts/build.sh --check        # bootstrap, and check every package name resolves
    sudo scripts/build.sh                # full build -> out/huginn-os-0.1-<date>-amd64.iso
    scripts/test-qemu.sh                 # boot it (UEFI); add --bios for legacy boot

Faster rebuilds: `--from rootfs` (skip debootstrap), `--from customise` (reuse the installed system), `--from image`
(only repack). Settings that stay off the repository go in `config/build.local.conf`, such as a nearer mirror or an
apt proxy. Every apt source is pinned to snapshot.ubuntu.com, and `out/*.manifest` lists every package in the image.

## Try the shell and apps without building

On any computer with Python 3 and PySide6:

    pip install PySide6
    python3 shell/huginn_shell.py --preview         # add --light, --realm bifrost, --open cc
    python3 apps/huginn_app.py files                # or mail, music, code, clips, tempo, easel, settings…
    python3 apps/huginn_app.py music --demo         # with sample content

## The repository

    compositor/                  Huginn's compositor (Rust, on Smithay), built inside the image
    shell/                       the shell: top bar, dock, start menu, Control Centre, widgets (Python + QML)
    apps/                        the apps (a Python host and QML for each), the shared kit, the portal backends
    qt/, gtk/                    Huginn's look for Qt and GTK apps
    tokens/                      design tokens, the one source for colours and shapes
    shaders/, pointers/, branding/   live wallpapers, pointers, logos
    prebuilt/                    the compositor and Qt look built ahead, for Software Update to hand out
    native/, patches/            a small C helper; patches to outside code built from source
    config/                      build settings, package lists, files copied into the image, hooks
    scripts/                     host setup, the build, QEMU, the CI smoke test, and scripts/tests/
    third_party/                 outside code built into the image, each with its licence (see Credits)
    docs/                        the screenshots, and docs/notes.md with everything in detail

## Tests

- Every push is checked by GitHub Actions: Python and shell syntax, and `scripts/ci-smoke.py`, which opens every app
  and the shell without a screen.
- `scripts/tests/` holds the deeper tests, run inside the built system and never as root. Some run the real thing:
  PipeWire and WirePlumber playing to test speakers and headphones, FFmpeg making and decoding files, LHDC built from
  Google's source.

## Credits

Huginn OS stands on a lot of other people's work. Each part keeps its own licence; the files are next to the code in
the repository, and under `/usr/share/doc` in the image.

**Built into the image from source**

| What | Used for | Licence |
|---|---|---|
| [Smithay](https://github.com/Smithay/smithay) | The compositor's base. It started from Anvil, Smithay's example compositor | MIT |
| [xwayland-satellite](https://github.com/Supreeeme/xwayland-satellite) | Running X11 apps | MPL-2.0 |
| [xdg-desktop-portal-wlr](https://github.com/emersion/xdg-desktop-portal-wlr) | Screen sharing | MIT |
| [whisper.cpp](https://github.com/ggml-org/whisper.cpp) | Dictation and live captions | MIT |
| [libiamf and oar](https://github.com/AOMediaCodec/libiamf) (Alliance for Open Media) | Playing Eclipsa Audio (IAMF) | BSD-3-Clause-Clear, AOM Patent License 1.0 |
| [PipeWire](https://pipewire.org)'s Bluetooth plugin | Rebuilt with LHDC, on the person's computer, only when asked | MIT |

Devices talks to Razer devices with reports laid out as the [OpenRazer](https://github.com/openrazer/openrazer) project
worked them out (GPL-2.0). Huginn's code is its own: OpenRazer's driver was the reference, not a part. Corsair
headsets' reports come from Huginn's own recordings of Corsair's software; their shape matches the one
[liquidctl](https://github.com/liquidctl/liquidctl) documents for Corsair's Commander Core.

**Built on the person's computer, only when asked (Huginn OS ships none of it)**

| What | Used for | Licence |
|---|---|---|
| Savitech's LHDC V5 encoder, from Google's [Android source](https://android.googlesource.com/platform/packages/modules/Bluetooth/) | LHDC for Bluetooth headphones | Apache 2.0 |
| [DBeidachazi/liblhdcv5](https://github.com/DBeidachazi/liblhdcv5) | A fallback copy of the same encoder; only the files whose hashes match Google's are used | Apache 2.0 |
| [FFmpeg](https://ffmpeg.org), with x264, x265 and fdk-aac | *Media formats built on this computer* | GPL 2.0 or later, with non-free parts (so it stays on that computer) |

**Data**

| What | Used for | Licence |
|---|---|---|
| The [SADIE II](https://www.york.ac.uk/sadie-project/) database, University of York: the Neumann KU100 responses, as published in Google's [Resonance Audio](https://github.com/resonance-audio/resonance-audio) | 3D sound for headphones | Apache 2.0 |
| [unicode-emoji-json](https://github.com/muan/unicode-emoji-json) by Mu-An Chiou, from Unicode's emoji data | The emoji picker | MIT; Unicode License v3 |
| Fonts: Inter, JetBrains Mono, Noto, Carlito, Caladea, Liberation (from Ubuntu) | The look, and documents from other office suites | SIL OFL 1.1, Apache 2.0 |

**From Ubuntu's archive** (each under its own licence): the system itself, Qt and PySide6, PipeWire and WirePlumber,
FFmpeg, MLT (Clips), FluidSynth and the FluidR3 GM sound font (Tempo), llama.cpp (Huginn AI), gamescope (Game
Mode), pyte (Terminal), Flatpak, and the drivers.

**Downloaded when someone chooses them**, under their own terms: Whisper speech models (OpenAI, MIT, from
whisper.cpp's page on Hugging Face), the AI models (Gemma under Google's Gemma Terms of Use, gpt-oss under Apache 2.0),
Argos Translate (MIT) and its language packs, and apps from Flathub.

**Online services the apps use**, only when they're used: [OpenStreetMap](https://www.openstreetmap.org/copyright)
(map data © OpenStreetMap contributors, ODbL; its tiles and Nominatim search), routing.openstreetmap.de (FOSSGIS),
[Open-Meteo](https://open-meteo.com) (weather, CC BY 4.0), Flathub (the App Store's catalogue), Apple's podcast
directory (Podcasts search), and Open VSX (extensions for Code).

## In detail

[docs/notes.md](docs/notes.md) has everything: how each part works, why it was made that way, and what was tested,
section by section as the work went.
