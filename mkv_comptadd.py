#!/usr/bin/env python3
"""
mkv_comptadd.py - MKV Audio Track Converter CLI

A standalone Python CLI tool to recursively scan a folder and its subfolders for MKV files,
inspect audio streams, and add E-AC-3 and AC-3 audio tracks labeled with '(comptadd)'.

Auto-bootstraps a virtual environment (.venv) and installs dependencies if needed.
Requires NO command-line arguments to run.
"""

import dataclasses
import json
import os
import shutil
import sys
import subprocess
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple

# ==============================================================================
# Auto-Bootstrapper for Virtual Environment & Dependencies
# ==============================================================================

REQUIRED_PACKAGES = ["rich>=13.0.0"]

def _is_venv() -> bool:
    """Check if the current process is running inside a virtual environment."""
    return (
        sys.prefix != sys.base_prefix
        or hasattr(sys, "real_prefix")
        or os.environ.get("VIRTUAL_ENV") is not None
    )

def _find_venv_python() -> Optional[Path]:
    """
    Search multiple candidate locations for an existing virtual environment Python binary.
    Searches script dir, working dir, and VIRTUAL_ENV environment variable.
    """
    script_dir = Path(__file__).parent.resolve()
    cwd = Path.cwd().resolve()
    
    candidate_dirs = [
        script_dir / ".venv",
        cwd / ".venv",
        script_dir / "venv",
        cwd / "venv",
        script_dir / "env",
        cwd / "env",
    ]

    if os.environ.get("VIRTUAL_ENV"):
        candidate_dirs.insert(0, Path(os.environ["VIRTUAL_ENV"]))

    for vdir in candidate_dirs:
        if sys.platform == "win32":
            bins = [vdir / "Scripts" / "python.exe", vdir / "python.exe"]
        else:
            bins = [vdir / "bin" / "python", vdir / "python"]

        for py_bin in bins:
            if py_bin.exists():
                return py_bin

    return None

def _inject_venv_site_packages(venv_dir: Path) -> None:
    """Inject virtual environment site-packages into sys.path when imported as a module."""
    if sys.platform == "win32":
        site_packages = venv_dir / "Lib" / "site-packages"
    else:
        site_packages = venv_dir / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    if site_packages.exists() and str(site_packages) not in sys.path:
        sys.path.insert(0, str(site_packages))

def _ensure_dependencies() -> None:
    """
    Forces the script to run inside a virtual environment (.venv).
    If running outside a venv, automatically finds or creates .venv,
    installs required dependencies (rich), and re-executes itself inside .venv.
    """
    # 1. If ALREADY inside a virtual environment (sys.prefix != sys.base_prefix)
    if _is_venv():
        try:
            import rich  # type: ignore
            return  # Everything is ready inside venv!
        except ImportError:
            print("[+] Installing required package 'rich' inside virtual environment...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", *REQUIRED_PACKAGES])
                return
            except Exception as err:
                print(f"Warning: Failed to install dependencies: {err}")
                return

    # 2. Running OUTSIDE a virtual environment -> Find any existing .venv
    existing_venv_python = _find_venv_python()

    if existing_venv_python:
        if __name__ == "__main__":
            args = [str(existing_venv_python), str(Path(__file__).resolve()), *sys.argv[1:]]
            if sys.platform == "win32":
                result = subprocess.run(args)
                sys.exit(result.returncode)
            else:
                try:
                    os.execv(str(existing_venv_python), args)
                except Exception:
                    result = subprocess.run(args)
                    sys.exit(result.returncode)
        else:
            _inject_venv_site_packages(existing_venv_python.parent.parent)
            return

    # 3. No existing virtual environment found anywhere -> Create new .venv in script directory
    script_dir = Path(__file__).parent.resolve()
    target_venv_dir = script_dir / ".venv"
    if sys.platform == "win32":
        new_venv_python = target_venv_dir / "Scripts" / "python.exe"
    else:
        new_venv_python = target_venv_dir / "bin" / "python"

    print("==================================================================")
    print("      MKV Audio Track Converter CLI (mkv-comptadd)")
    print("==================================================================")
    print(f"[+] Creating new virtual environment: {target_venv_dir}...")

    import venv
    try:
        venv.create(target_venv_dir, with_pip=True)
        print("[+] Created virtual environment (.venv)")
    except Exception as err:
        print(f"Warning: Virtualenv creation failed ({err}).")
        try:
            import rich  # type: ignore
            return
        except ImportError:
            print("Attempting to install 'rich' into current Python environment...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", *REQUIRED_PACKAGES])
            return

    print("[+] Installing requirements ('rich') into .venv...")
    try:
        subprocess.check_call([str(new_venv_python), "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
        subprocess.check_call([str(new_venv_python), "-m", "pip", "install", "--quiet", *REQUIRED_PACKAGES])
        print("[+] Dependencies successfully installed in .venv.")
    except subprocess.CalledProcessError as err:
        print(f"Warning during package installation: {err}")

    # Re-execute script inside newly created virtual environment
    if __name__ == "__main__":
        print("[+] Launching script inside virtual environment...\n")
        args = [str(new_venv_python), str(Path(__file__).resolve()), *sys.argv[1:]]
        if sys.platform == "win32":
            result = subprocess.run(args)
            sys.exit(result.returncode)
        else:
            try:
                os.execv(str(new_venv_python), args)
            except Exception:
                result = subprocess.run(args)
                sys.exit(result.returncode)






# Run bootstrap check before loading rich imports
_ensure_dependencies()

# Try loading rich modules; fallback to standard print/input if unavailable
try:
    from rich.console import Console
    from rich.prompt import Prompt, Confirm
    from rich.panel import Panel
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
    from rich import print as rprint
    HAVE_RICH = True
    console = Console()
except ImportError:
    HAVE_RICH = False
    console = None


# ==============================================================================
# Data Models
# ==============================================================================

@dataclasses.dataclass
class AudioTrack:
    index: int                  # Overall stream index in FFprobe (e.g. 1)
    audio_index: int            # Audio stream index (e.g. 0 for first audio track)
    codec_name: str             # e.g., 'truehd', 'dts', 'eac3', 'ac3', 'flac', 'aac'
    channels: int               # e.g., 6, 8, 2
    channel_layout: str         # e.g., '5.1', '7.1', 'stereo'
    language: str               # e.g., 'eng', 'fre'
    title: str                  # e.g., 'Surround 5.1' or empty
    is_default: bool            # Stream disposition default flag
    is_forced: bool             # Stream disposition forced flag
    has_comptadd_tag: bool      # True if track title or metadata contains '(comptadd)'

@dataclasses.dataclass
class MkvFileInfo:
    path: Path
    filename: str
    audio_tracks: List[AudioTrack]
    has_existing_comptadd: bool
    best_source_track: Optional[AudioTrack]

@dataclasses.dataclass
class Options:
    folder_path: Path
    recursive: bool
    add_eac3: bool
    add_ac3: bool
    eac3_bitrate: str
    ac3_bitrate: str
    skip_existing_comptadd: bool
    dry_run: bool


# ==============================================================================
# FFmpeg & FFprobe Utility Functions
# ==============================================================================

def check_ffmpeg_available() -> Tuple[bool, bool]:
    """Check if ffmpeg and ffprobe are available in system PATH."""
    ffmpeg_ok = shutil.which("ffmpeg") is not None
    ffprobe_ok = shutil.which("ffprobe") is not None
    return ffmpeg_ok, ffprobe_ok

def probe_mkv(file_path: Path) -> Optional[MkvFileInfo]:
    """
    Probe an MKV file using ffprobe and return parsed MkvFileInfo.
    """
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_streams",
        "-show_format",
        "-of", "json",
        str(file_path)
    ]
    try:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        data = json.loads(result.stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError, FileNotFoundError):
        return None

    streams = data.get("streams", [])
    audio_tracks: List[AudioTrack] = []
    audio_counter = 0

    for s in streams:
        if s.get("codec_type") != "audio":
            continue

        tags = s.get("tags", {})
        title = tags.get("title", tags.get("TITLE", ""))
        language = tags.get("language", tags.get("LANGUAGE", "und"))

        disposition = s.get("disposition", {})
        is_default = bool(disposition.get("default", 0))
        is_forced = bool(disposition.get("forced", 0))

        channels = int(s.get("channels", 2))
        channel_layout = s.get("channel_layout", "")
        if not channel_layout:
            if channels == 6:
                channel_layout = "5.1"
            elif channels == 8:
                channel_layout = "7.1"
            elif channels == 2:
                channel_layout = "stereo"
            elif channels == 1:
                channel_layout = "mono"
            else:
                channel_layout = f"{channels}ch"

        has_tag = "(comptadd)" in title.lower() or "(comptadd)" in str(tags).lower()

        track = AudioTrack(
            index=int(s.get("index", 0)),
            audio_index=audio_counter,
            codec_name=s.get("codec_name", "unknown").lower(),
            channels=channels,
            channel_layout=channel_layout,
            language=language,
            title=title,
            is_default=is_default,
            is_forced=is_forced,
            has_comptadd_tag=has_tag
        )
        audio_tracks.append(track)
        audio_counter += 1

    if not audio_tracks:
        return MkvFileInfo(
            path=file_path,
            filename=file_path.name,
            audio_tracks=[],
            has_existing_comptadd=False,
            best_source_track=None
        )

    has_existing_comptadd = any(t.has_comptadd_tag for t in audio_tracks)

    # Select best source track:
    # Priority: 1. English/primary with highest channels, 2. default track, 3. first audio track with highest channels
    best_track = select_best_source_track(audio_tracks)

    return MkvFileInfo(
        path=file_path,
        filename=file_path.name,
        audio_tracks=audio_tracks,
        has_existing_comptadd=has_existing_comptadd,
        best_source_track=best_track
    )

def select_best_source_track(tracks: List[AudioTrack]) -> AudioTrack:
    """Select the optimal source audio track for transcoding to EAC3/AC3."""
    # Filter out tracks that are already comptadd
    clean_tracks = [t for t in tracks if not t.has_comptadd_tag]
    candidate_list = clean_tracks if clean_tracks else tracks

    # High quality codecs preferred
    codec_rank = {
        "truehd": 10,
        "dts": 9,
        "flac": 8,
        "pcm_s24le": 7,
        "pcm_s16le": 7,
        "eac3": 6,
        "ac3": 5,
        "aac": 4,
        "opus": 4,
    }

    def track_score(t: AudioTrack) -> Tuple[int, int, int, int]:
        lang_score = 2 if t.language in ("eng", "en", "english") else (1 if t.language != "und" else 0)
        default_score = 1 if t.is_default else 0
        c_score = codec_rank.get(t.codec_name, 1)
        return (lang_score, t.channels, c_score, default_score)

    sorted_tracks = sorted(candidate_list, key=track_score, reverse=True)
    return sorted_tracks[0]

def get_language_display_name(lang_code: str) -> str:
    """Convert common ISO language codes to user-friendly titles."""
    code_map = {
        "eng": "English", "en": "English",
        "fre": "French", "fra": "French", "fr": "French",
        "spa": "Spanish", "es": "Spanish",
        "ger": "German", "deu": "German", "de": "German",
        "ita": "Italian", "it": "Italian",
        "jpn": "Japanese", "ja": "Japanese",
        "chi": "Chinese", "zho": "Chinese", "zh": "Chinese",
        "rus": "Russian", "ru": "Russian",
        "por": "Portuguese", "pt": "Portuguese",
    }
    return code_map.get(lang_code.lower(), lang_code.upper() if lang_code and lang_code != "und" else "")

def format_track_title(source_track: AudioTrack, target_codec: str, channels: int) -> str:
    """
    Format conventional audio track title with '(comptadd)' at the end.
    Example output: 'English (E-AC-3 5.1) (comptadd)' or 'English (AC-3 5.1) (comptadd)'
    """
    lang_name = get_language_display_name(source_track.language)

    if target_codec == "eac3":
        codec_label = "E-AC-3"
    elif target_codec == "ac3":
        codec_label = "AC-3"
    else:
        codec_label = target_codec.upper()

    if channels == 6:
        channel_desc = "5.1"
    elif channels == 8:
        channel_desc = "7.1"
    elif channels == 2:
        channel_desc = "2.0"
    elif channels == 1:
        channel_desc = "Mono"
    else:
        channel_desc = f"{channels}ch"

    prefix = f"{lang_name} " if lang_name else ""
    return f"{prefix}({codec_label} {channel_desc}) (comptadd)"

def build_ffmpeg_command(
    file_info: MkvFileInfo,
    temp_output_path: Path,
    options: Options
) -> List[str]:
    """
    Build FFmpeg command line arguments to stream-copy existing video/audio/subtitles
    and append new E-AC-3 and/or AC-3 audio tracks with (comptadd) titles.
    """
    source_track = file_info.best_source_track
    if not source_track:
        raise ValueError(f"No valid source audio track found in {file_info.filename}")

    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-ignore_unknown",
        "-i", str(file_info.path),
        "-map", "0:v?",
        "-map", "0:a?",
        "-map", "0:s?",
        "-map", "0:t?",
        "-c", "copy",
        "-max_interleave_delta", "0",
    ]


    new_stream_audio_idx = len(file_info.audio_tracks)

    def add_track_encoding(target_codec: str, bitrate: str):
        nonlocal new_stream_audio_idx
        src_a_idx = source_track.audio_index

        # Map the source audio track again
        cmd.extend(["-map", f"0:a:{src_a_idx}"])

        # Determine target channels: cap AC-3 and E-AC-3 compatibility at 6 channels (5.1) or source channels if <= 6
        target_channels = min(source_track.channels, 6)
        if target_channels == 0:
            target_channels = 2

        track_title = format_track_title(source_track, target_codec, target_channels)

        # Codec and bitrate
        cmd.extend([f"-c:a:{new_stream_audio_idx}", target_codec])
        cmd.extend([f"-b:a:{new_stream_audio_idx}", bitrate])

        # Downmix if source channels > target_channels
        if source_track.channels > target_channels:
            cmd.extend([f"-ac:a:{new_stream_audio_idx}", str(target_channels)])

        # Set stream metadata
        cmd.extend([f"-metadata:s:a:{new_stream_audio_idx}", f"title={track_title}"])
        if source_track.language:
            cmd.extend([f"-metadata:s:a:{new_stream_audio_idx}", f"language={source_track.language}"])

        # Ensure new track is not default/forced unless source was default
        cmd.extend([f"-disposition:a:{new_stream_audio_idx}", "0"])

        new_stream_audio_idx += 1

    if options.add_eac3:
        add_track_encoding("eac3", options.eac3_bitrate)

    if options.add_ac3:
        add_track_encoding("ac3", options.ac3_bitrate)

    cmd.append(str(temp_output_path))
    return cmd


# ==============================================================================
# Directory Scanner & Batch Processor
# ==============================================================================

def find_mkv_files(folder_path: Path, recursive: bool) -> List[Path]:
    """Find all .mkv files in the given folder (recursively if specified)."""
    mkv_files = []
    if recursive:
        for root, _, files in os.walk(folder_path):
            for file in files:
                if file.lower().endswith(".mkv"):
                    mkv_files.append(Path(root) / file)
    else:
        for item in folder_path.iterdir():
            if item.is_file() and item.name.lower().endswith(".mkv"):
                mkv_files.append(item)
    return sorted(mkv_files)

def process_single_mkv(
    mkv_path: Path,
    options: Options
) -> Tuple[bool, str]:
    """
    Inspects and processes a single MKV file.
    Returns (success_status, message).
    """
    file_info = probe_mkv(mkv_path)
    if not file_info:
        return False, "Failed to probe file with ffprobe."

    if not file_info.audio_tracks:
        return False, "Skipped: File has no audio tracks."

    if options.skip_existing_comptadd and file_info.has_existing_comptadd:
        return True, "Skipped: File already contains (comptadd) track."

    if not file_info.best_source_track:
        return False, "No suitable source audio track found."

    if options.dry_run:
        eac3_str = f"E-AC-3 ({options.eac3_bitrate})" if options.add_eac3 else ""
        ac3_str = f"AC-3 ({options.ac3_bitrate})" if options.add_ac3 else ""
        tracks_to_add = " & ".join(filter(None, [eac3_str, ac3_str]))
        src_name = f"Track #{file_info.best_source_track.audio_index + 1} ({file_info.best_source_track.codec_name.upper()} {file_info.best_source_track.channel_layout})"
        return True, f"[PREVIEW MODE] Would add {tracks_to_add} derived from {src_name}"


    # Temporary file output in same directory
    temp_file = mkv_path.parent / f"{mkv_path.stem}.tmp.mkv"
    if temp_file.exists():
        try:
            temp_file.unlink()
        except OSError:
            pass

    try:
        cmd = build_ffmpeg_command(file_info, temp_file, options)
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        if result.returncode != 0:
            if temp_file.exists():
                temp_file.unlink()
            err_msg = result.stderr.strip().split("\n")[-1] if result.stderr else "FFmpeg exit non-zero"
            return False, f"FFmpeg error: {err_msg}"

        if not temp_file.exists() or temp_file.stat().st_size == 0:
            if temp_file.exists():
                temp_file.unlink()
            return False, "Output temporary file was empty or missing."

        # Atomically replace original file with output file
        shutil.move(str(temp_file), str(mkv_path))
        return True, "Successfully added audio tracks with (comptadd) tag."

    except Exception as e:
        if temp_file.exists():
            try:
                temp_file.unlink()
            except OSError:
                pass
        return False, f"Error: {str(e)}"


# ==============================================================================
# Interactive CLI Interface
# ==============================================================================

def print_header():
    venv_label = f"[green]✓ Environment: Python Virtualenv ({sys.prefix})[/green]" if _is_venv() else "[yellow]Environment: System Python[/yellow]"
    if HAVE_RICH and console:
        console.print(Panel.fit(
            "[bold cyan]MKV Audio Track Converter CLI[/bold cyan]\n"
            "[dim]Recursively add E-AC-3 & AC-3 tracks tagged with '(comptadd)'[/dim]\n"
            f"{venv_label}",
            border_style="cyan"
        ))
    else:
        print("==================================================================")
        print("                 MKV Audio Track Converter CLI")
        print("  Recursively add E-AC-3 & AC-3 tracks tagged with '(comptadd)'")
        print(f"  {venv_label.replace('[green]', '').replace('[/green]', '').replace('[yellow]', '').replace('[/yellow]', '')}")
        print("==================================================================")


def prompt_user_options() -> Options:
    """Interactively collect user processing options."""
    print_header()

    # Check FFmpeg availability
    ffmpeg_ok, ffprobe_ok = check_ffmpeg_available()
    if not ffmpeg_ok or not ffprobe_ok:
        msg = "ERROR: 'ffmpeg' or 'ffprobe' not found in system PATH.\nPlease install FFmpeg and make sure it is added to your PATH environment variable."
        if HAVE_RICH and console:
            console.print(f"[bold red]{msg}[/bold red]")
        else:
            print(msg)
        sys.exit(1)

    # 1. Folder Path Prompt
    while True:
        if HAVE_RICH:
            folder_str = Prompt.ask("\n[bold yellow]Enter directory path to scan[/bold yellow]").strip()
        else:
            folder_str = input("\nEnter directory path to scan: ").strip()

        # Strip enclosing quotes if user drag-and-dropped a folder
        folder_str = folder_str.strip('"').strip("'")
        target_path = Path(folder_str).expanduser().resolve()

        if target_path.exists() and target_path.is_dir():
            break
        else:
            msg = f"Directory '{target_path}' does not exist or is not a folder. Please try again."
            if HAVE_RICH:
                rprint(f"[red]{msg}[/red]")
            else:
                print(msg)

    # 2. Recursive Prompt
    if HAVE_RICH:
        recursive = Confirm.ask("Search subfolders recursively?", default=True)
    else:
        ans = input("Search subfolders recursively? [Y/n]: ").strip().lower()
        recursive = ans != "n"

    # 3. Audio Codec Selection
    if HAVE_RICH:
        console.print("\n[bold]Audio Track Options:[/bold]")
        console.print("  [cyan]1.[/cyan] Add Both E-AC-3 & AC-3 [dim](Recommended for TV/Soundbar compatibility)[/dim]")
        console.print("  [cyan]2.[/cyan] Add E-AC-3 (Dolby Digital Plus) only")
        console.print("  [cyan]3.[/cyan] Add AC-3 (Dolby Digital) only")
        choice = Prompt.ask("Select option", choices=["1", "2", "3"], default="1")
    else:
        print("\nAudio Track Options:")
        print("  1. Add Both E-AC-3 & AC-3 (Recommended)")
        print("  2. Add E-AC-3 (Dolby Digital Plus) only")
        print("  3. Add AC-3 (Dolby Digital) only")
        choice = input("Select option [1-3] (default 1): ").strip() or "1"

    add_eac3 = choice in ("1", "2")
    add_ac3 = choice in ("1", "3")

    # 4. Bitrates
    eac3_bitrate = "640k"
    ac3_bitrate = "640k"

    if HAVE_RICH:
        use_default_bitrates = Confirm.ask("Use default bitrates (E-AC-3: 640k, AC-3: 640k)?", default=True)
    else:
        ans = input("Use default bitrates (E-AC-3: 640k, AC-3: 640k)? [Y/n]: ").strip().lower()
        use_default_bitrates = ans != "n"

    if not use_default_bitrates:
        if add_eac3:
            if HAVE_RICH:
                eac3_bitrate = Prompt.ask("Enter E-AC-3 bitrate", default="640k")
            else:
                eac3_bitrate = input("Enter E-AC-3 bitrate (default 640k): ").strip() or "640k"
        if add_ac3:
            if HAVE_RICH:
                ac3_bitrate = Prompt.ask("Enter AC-3 bitrate", default="640k")
            else:
                ac3_bitrate = input("Enter AC-3 bitrate (default 640k): ").strip() or "640k"

    # 5. Skip existing (comptadd) files
    if HAVE_RICH:
        skip_existing = Confirm.ask("Skip files that already contain (comptadd) tracks?", default=True)
    else:
        ans = input("Skip files that already contain (comptadd) tracks? [Y/n]: ").strip().lower()
        skip_existing = ans != "n"

    # 6. Preview / Simulation Mode Option
    if HAVE_RICH:
        dry_run = Confirm.ask(
            "Run in Preview / Simulation Mode? (Safely tests scan and shows changes WITHOUT modifying files)",
            default=False
        )
    else:
        ans = input("Run in Preview / Simulation Mode? (Tests scan WITHOUT modifying files) [y/N]: ").strip().lower()
        dry_run = ans == "y"


    return Options(
        folder_path=target_path,
        recursive=recursive,
        add_eac3=add_eac3,
        add_ac3=add_ac3,
        eac3_bitrate=eac3_bitrate,
        ac3_bitrate=ac3_bitrate,
        skip_existing_comptadd=skip_existing,
        dry_run=dry_run
    )

def run_cli():
    """Main CLI Execution Loop."""
    options = prompt_user_options()

    if HAVE_RICH and console:
        console.print(f"\n[bold green]Scanning directory:[/bold green] {options.folder_path}")
        if options.recursive:
            console.print("[dim]Mode: Recursive subfolder scan enabled[/dim]")
    else:
        print(f"\nScanning directory: {options.folder_path}")

    mkv_files = find_mkv_files(options.folder_path, options.recursive)

    if not mkv_files:
        msg = f"No .mkv files found in '{options.folder_path}'."
        if HAVE_RICH and console:
            console.print(f"[bold red]{msg}[/bold red]")
        else:
            print(msg)
        return

    if HAVE_RICH and console:
        console.print(f"Found [bold cyan]{len(mkv_files)}[/bold cyan] MKV file(s).\n")
    else:
        print(f"Found {len(mkv_files)} MKV file(s).\n")

    # Summary table before starting
    if HAVE_RICH and console:
        table = Table(title="Execution Plan", border_style="cyan")
        table.add_column("Setting", style="bold yellow")
        table.add_column("Value", style="bold white")

        table.add_row("Target Directory", str(options.folder_path))
        table.add_row("Recursive Scan", "Yes" if options.recursive else "No")
        table.add_row("E-AC-3 Track", f"Yes ({options.eac3_bitrate})" if options.add_eac3 else "No")
        table.add_row("AC-3 Track", f"Yes ({options.ac3_bitrate})" if options.add_ac3 else "No")
        table.add_row("Skip Existing (comptadd)", "Yes" if options.skip_existing_comptadd else "No")
        table.add_row("Execution Mode", "[bold yellow]PREVIEW / SIMULATION MODE (Safe preview - 0 files changed)[/bold yellow]" if options.dry_run else "[bold green]LIVE ENCODING MODE (Files will be updated)[/bold green]")


        console.print(table)
        console.print("")

        if not Confirm.ask("Proceed with execution?", default=True):
            console.print("[bold yellow]Operation cancelled by user.[/bold yellow]")
            return

def execute_batch(mkv_files: List[Path], options: Options) -> Tuple[int, int, int]:
    """Execute batch processing for a list of MKV files."""
    success_count = 0
    skipped_count = 0
    failed_count = 0

    if HAVE_RICH and console:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console
        ) as progress:
            task_id = progress.add_task("[cyan]Processing MKVs...", total=len(mkv_files))

            for mkv in mkv_files:
                progress.update(task_id, description=f"[cyan]Processing:[/cyan] {mkv.name}")
                success, msg = process_single_mkv(mkv, options)

                if success:
                    if "Skipped" in msg:
                        skipped_count += 1
                        console.print(f"  [yellow]• {mkv.name}[/yellow]: {msg}")
                    else:
                        success_count += 1
                        console.print(f"  [green]✓ {mkv.name}[/green]: {msg}")
                else:
                    failed_count += 1
                    console.print(f"  [bold red]✗ {mkv.name}[/bold red]: {msg}")

                progress.advance(task_id)
    else:
        for idx, mkv in enumerate(mkv_files, 1):
            print(f"[{idx}/{len(mkv_files)}] Processing {mkv.name}...")
            success, msg = process_single_mkv(mkv, options)
            if success:
                if "Skipped" in msg:
                    skipped_count += 1
                    print(f"  - {mkv.name}: {msg}")
                else:
                    success_count += 1
                    print(f"  + {mkv.name}: {msg}")
            else:
                failed_count += 1
                print(f"  ! {mkv.name}: {msg}")

    return success_count, skipped_count, failed_count

def run_cli():
    """Main CLI Execution Loop."""
    options = prompt_user_options()

    if HAVE_RICH and console:
        console.print(f"\n[bold green]Scanning directory:[/bold green] {options.folder_path}")
        if options.recursive:
            console.print("[dim]Mode: Recursive subfolder scan enabled[/dim]")
    else:
        print(f"\nScanning directory: {options.folder_path}")

    mkv_files = find_mkv_files(options.folder_path, options.recursive)

    if not mkv_files:
        msg = f"No .mkv files found in '{options.folder_path}'."
        if HAVE_RICH and console:
            console.print(f"[bold red]{msg}[/bold red]")
        else:
            print(msg)
        return

    if HAVE_RICH and console:
        console.print(f"Found [bold cyan]{len(mkv_files)}[/bold cyan] MKV file(s).\n")
    else:
        print(f"Found {len(mkv_files)} MKV file(s).\n")

    # Summary table before starting
    if HAVE_RICH and console:
        table = Table(title="Execution Plan", border_style="cyan")
        table.add_column("Setting", style="bold yellow")
        table.add_column("Value", style="bold white")

        table.add_row("Target Directory", str(options.folder_path))
        table.add_row("Recursive Scan", "Yes" if options.recursive else "No")
        table.add_row("E-AC-3 Track", f"Yes ({options.eac3_bitrate})" if options.add_eac3 else "No")
        table.add_row("AC-3 Track", f"Yes ({options.ac3_bitrate})" if options.add_ac3 else "No")
        table.add_row("Skip Existing (comptadd)", "Yes" if options.skip_existing_comptadd else "No")
        table.add_row("Execution Mode", "[bold yellow]PREVIEW / SIMULATION MODE (Safe preview - 0 files changed)[/bold yellow]" if options.dry_run else "[bold green]LIVE ENCODING MODE (Files will be updated)[/bold green]")

        console.print(table)
        console.print("")

        if not Confirm.ask("Proceed with execution?", default=True):
            console.print("[bold yellow]Operation cancelled by user.[/bold yellow]")
            return

    # Processing Loop
    success_count, skipped_count, failed_count = execute_batch(mkv_files, options)

    # Summary
    if HAVE_RICH and console:
        console.print("")
        console.print(Panel.fit(
            f"[bold green]Run Complete![/bold green]\n\n"
            f"[bold green]Processed successfully:[/bold green] {success_count}\n"
            f"[bold yellow]Skipped:[/bold yellow] {skipped_count}\n"
            f"[bold red]Failed:[/bold red] {failed_count}",
            title="Preview Summary" if options.dry_run else "Summary",
            border_style="cyan" if options.dry_run else "green"
        ))
    else:
        print("\n==================================================")
        print("               Run Complete")
        print(f"  Successfully processed: {success_count}")
        print(f"  Skipped:                {skipped_count}")
        print(f"  Failed:                 {failed_count}")
        print("==================================================")

    # If this was a Preview / Simulation run, offer to execute for REAL now!
    if options.dry_run:
        if HAVE_RICH and console:
            console.print("")
            run_real = Confirm.ask(
                "[bold yellow]Preview complete! Would you like to execute these audio additions for REAL now?[/bold yellow]",
                default=True
            )
        else:
            print("")
            ans = input("Preview complete! Would you like to execute these audio additions for REAL now? [Y/n]: ").strip().lower()
            run_real = ans != "n"

        if run_real:
            options.dry_run = False
            if HAVE_RICH and console:
                console.print("\n[bold green]Starting Live Encoding Mode...[/bold green]\n")
            else:
                print("\nStarting Live Encoding Mode...\n")

            live_success, live_skipped, live_failed = execute_batch(mkv_files, options)

            if HAVE_RICH and console:
                console.print("")
                console.print(Panel.fit(
                    f"[bold green]Live Processing Complete![/bold green]\n\n"
                    f"[bold green]Processed successfully:[/bold green] {live_success}\n"
                    f"[bold yellow]Skipped:[/bold yellow] {live_skipped}\n"
                    f"[bold red]Failed:[/bold red] {live_failed}",
                    title="Final Summary",
                    border_style="green"
                ))
            else:
                print("\n==================================================")
                print("            Live Processing Complete")
                print(f"  Successfully processed: {live_success}")
                print(f"  Skipped:                {live_skipped}")
                print(f"  Failed:                 {live_failed}")
                print("==================================================")



# ==============================================================================
# Main Entry Point
# ==============================================================================

if __name__ == "__main__":
    try:
        run_cli()
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
        sys.exit(0)
