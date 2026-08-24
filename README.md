# 🎬 MKV Audio Track Converter CLI (`mkv_comptadd.py`)

[![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![FFmpeg Required](https://img.shields.io/badge/dependency-FFmpeg-red.svg)](https://ffmpeg.org/)
[![Code Style](https://img.shields.io/badge/code%20style-pep8-green.svg)](https://www.python.org/dev/peps/pep-0008/)

A zero-config, self-bootstrapping Python CLI tool that recursively scans directories for `.mkv` video files and appends compatible **E-AC-3 (Dolby Digital Plus)** and **AC-3 (Dolby Digital)** audio tracks with conventional metadata title tags ending in `(comptadd)`.

Designed for **maximum user-friendliness and zero setup**: requires **no command-line arguments to run** and **automatically manages its own Python virtual environment** when launched.

---

## 📸 Terminal Interface

```text
╭───────────────────────────────────────────────────────────────╮
│ MKV Audio Track Converter CLI                                 │
│ Recursively add E-AC-3 & AC-3 tracks tagged with '(comptadd)' │
│ ✓ Environment: Python Virtualenv (.venv)                      │
╰───────────────────────────────────────────────────────────────╯

Enter directory path to scan: C:\Media\Movies

Search subfolders recursively? [Y/n]: y

Audio Track Options:
  1. Add Both E-AC-3 & AC-3 (Recommended for TV/Soundbar compatibility)
  2. Add E-AC-3 (Dolby Digital Plus) only
  3. Add AC-3 (Dolby Digital) only
Select option [1-3] (default 1): 1

Use default bitrates (E-AC-3: 640k, AC-3: 640k)? [Y/n]: y
Skip files that already contain (comptadd) tracks? [Y/n]: y
Run in Preview / Simulation Mode? (Tests scan WITHOUT modifying files) [y/N]: y
```

---

## ✨ Key Features

- ⚡ **Zero Setup / Self-Bootstrapping**: Automatically finds or creates a local `.venv` virtual environment and installs dependencies (`rich`). No manual `pip` or environment setup required!
- 🔁 **Recursive Directory Walker**: Scans top-level folders and all nested subdirectories for `.mkv` files.
- 🔊 **Smart Stream Copying & Encoding**:
  - Preserves all existing video, audio, subtitle, and attachment streams untouched (`-c copy`).
  - Automatically identifies the best source audio stream (e.g. TrueHD 7.1, DTS-HD MA, FLAC, English primary track).
  - Encodes E-AC-3 and AC-3 compatibility tracks with optimal channel downmixing (up to 5.1 / 6 channels).
- 🏷️ **Conventional Track Metadata Naming**: Automatically titles new streams with the `(comptadd)` suffix:
  - `English (E-AC-3 5.1) (comptadd)`
  - `English (AC-3 5.1) (comptadd)`
- 🛡️ **Safe Atomic File Updates**: Encodes to a temporary `.tmp.mkv` file first and replaces original files atomically upon successful completion. Never corrupts original media files if interrupted.
- 🧪 **Preview / Simulation Mode**: Test scan files and preview planned track additions with zero risk.
- 🔄 **Post-Preview Live Execution**: Seamlessly switch from Preview Mode to Live Encoding Mode with a single prompt—no re-entering folder paths!
- 📺 **4K & WEB-DL Metadata Support**: Uses `-ignore_unknown` and `-max_interleave_delta 0` to cleanly process 4K Dolby Vision, HDR10+, and Web-DL releases without packet drop errors.

---

## 📋 Prerequisites

1. **Python 3.8 or higher** installed on your system.
2. **FFmpeg & FFprobe** installed and added to your system `PATH` environment variable:
   - **Windows**:
     ```powershell
     winget install FFmpeg
     ```
     *(Or download from [ffmpeg.org](https://ffmpeg.org/download.html) and add `ffmpeg/bin` to your System Environment PATH)*
   - **macOS**:
     ```bash
     brew install ffmpeg
     ```
   - **Linux (Ubuntu/Debian)**:
     ```bash
     sudo apt update && sudo apt install -y ffmpeg
     ```

---

## 🚀 Quick Start

1. Clone or download this repository.
2. Open your terminal in the project directory and run:

```bash
python mkv_comptadd.py
```

The script will automatically detect your environment, configure `.venv`, launch the interactive wizard, and guide you step by step.

---

## ⚙️ Bitrate & Channel Guidelines

| Audio Codec | Default Bitrate | Max Spec Bitrate | Supported Channels | Recommended Use |
| :--- | :--- | :--- | :--- | :--- |
| **AC-3** *(Dolby Digital)* | **640 kbps** (`640k`) | 640 kbps | Up to 5.1 (6ch) | Older TVs, legacy soundbars, optical audio connections |
| **E-AC-3** *(Dolby Digital Plus)* | **640 kbps** (`640k`) | 3072 kbps | Up to 5.1 (6ch) | Modern Smart TVs, eARC, streaming device passthrough |

---

## 📂 Repository Structure

```text
audio-track-tool/
├── mkv_comptadd.py          # Standalone executable CLI script (self-bootstrapping)
├── requirements.txt         # Dependency manifest (rich, pytest)
├── README.md                # Full project documentation & guide
├── LICENSE                  # MIT License
├── .gitignore               # Git exclusion rules
└── tests/
    └── test_mkv_comptadd.py # Automated unit test suite
```

## 📄 License

Distributed under the **MIT License**. See [`LICENSE`](LICENSE) for details.
