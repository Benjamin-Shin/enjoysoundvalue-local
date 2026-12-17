"""Mix voice clips onto a video and burn ASS subtitles with FFmpeg."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from runtime import fonts_dir, tool_path

# Keep ids aligned with src/remotion/title-typography.ts TITLE_FONTS.
FONT_FILES = {
    "notoSansKR": ("Noto Sans KR", "NotoSansKR[wght].ttf", False),
    "ibmPlexSansKR": ("IBM Plex Sans KR", "IBMPlexSansKR-Regular.ttf", False),
    "nanumGothic": ("NanumGothic", "NanumGothic-Regular.ttf", False),
    "notoSerifKR": ("Noto Serif KR", "NotoSerifKR[wght].ttf", False),
    "nanumMyeongjo": ("NanumMyeongjo", "NanumMyeongjo-Regular.ttf", False),
    "gowunBatang": ("Gowun Batang", "GowunBatang-Regular.ttf", False),
}

SYSTEM_FONTS = {
    "malgun": ("Malgun Gothic", False),
    "georgia": ("Georgia", True),
    "times": ("Times New Roman", False),
    "consolas": ("Consolas", False),
}

FONT_URLS = {
    "NotoSansKR[wght].ttf": "https://github.com/google/fonts/raw/main/ofl/notosanskr/NotoSansKR%5Bwght%5D.ttf",
    "IBMPlexSansKR-Regular.ttf": "https://github.com/google/fonts/raw/main/ofl/ibmplexsanskr/IBMPlexSansKR-Regular.ttf",
    "NanumGothic-Regular.ttf": "https://github.com/google/fonts/raw/main/ofl/nanumgothic/NanumGothic-Regular.ttf",
    "NotoSerifKR[wght].ttf": "https://github.com/google/fonts/raw/main/ofl/notoserifkr/NotoSerifKR%5Bwght%5D.ttf",
    "NanumMyeongjo-Regular.ttf": "https://github.com/google/fonts/raw/main/ofl/nanummyeongjo/NanumMyeongjo-Regular.ttf",
    "GowunBatang-Regular.ttf": "https://github.com/google/fonts/raw/main/ofl/gowunbatang/GowunBatang-Regular.ttf",
}


def fonts_ready() -> bool:
    folder = fonts_dir()
    return all((folder / name).exists() for name in FONT_URLS)


def ensure_fonts() -> None:
    folder = fonts_dir()
    if fonts_ready():
        return
    import urllib.request

    for name, url in FONT_URLS.items():
        target = folder / name
        if target.exists() and target.stat().st_size > 0:
            continue
        temporary = target.with_suffix(target.suffix + ".part")
        urllib.request.urlretrieve(url, temporary)
        temporary.replace(target)


def _ass_time(seconds: float) -> str:
    value = max(0.0, float(seconds))
    hours = int(value // 3600)
    minutes = int((value % 3600) // 60)
    remain = value % 60
    return f"{hours}:{minutes:02d}:{remain:05.2f}"


def _ass_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")


def _font_override(font_id: str, font_size: int) -> str:
    if font_id in FONT_FILES:
        name, _file, italic = FONT_FILES[font_id]
    else:
        name, italic = SYSTEM_FONTS.get(font_id, ("Malgun Gothic", False))
    size = max(8, min(200, int(font_size)))
    italic_tag = "\\i1" if italic else "\\i0"
    return f"{{\\fn{name}\\fs{size}{italic_tag}\\an2}}"


def _subtitle_text(text: str) -> str:
    parts = [part.strip() for part in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    kept = [part for part in parts if part][:2]
    return "\n".join(kept)


def _write_ass(path: Path, cues: list[dict], width: int, height: int, background: bool) -> None:
    style_name = "Box" if background else "Default"
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {max(1, width)}",
        f"PlayResY: {max(1, height)}",
        "WrapStyle: 0",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Malgun Gothic,48,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,2,0,2,40,40,48,1",
        "Style: Box,Malgun Gothic,48,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,3,16,0,2,40,40,48,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for cue in cues:
        text = _subtitle_text(str(cue.get("text", "")))
        if not text:
            continue
        start = _ass_time(float(cue.get("startSec", 0)))
        end = _ass_time(float(cue.get("endSec", 0)))
        override = _font_override(str(cue.get("fontId", "malgun")), int(cue.get("fontSize", 48)))
        lines.append(f"Dialogue: 0,{start},{end},{style_name},,0,0,0,,{override}{_ass_escape(text)}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _escape_filter_path(path: Path) -> str:
    text = path.resolve().as_posix().replace("'", r"\'")
    return text.replace(":", r"\:")


def _probe_duration(ffmpeg: Path, ffprobe: Path | None, video: Path) -> float:
    if ffprobe is not None:
        result = subprocess.run(
            [
                str(ffprobe),
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=nw=1:nk=1",
                str(video),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        try:
            return max(0.1, float(result.stdout.strip()))
        except ValueError:
            pass
    details = _ffmpeg_details(ffmpeg, video)
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", details)
    if not match:
        return 0.1
    hours, minutes, seconds = match.groups()
    return max(0.1, int(hours) * 3600 + int(minutes) * 60 + float(seconds))


def _has_audio(ffmpeg: Path, ffprobe: Path | None, video: Path) -> bool:
    if ffprobe is not None:
        result = subprocess.run(
            [
                str(ffprobe),
                "-v",
                "error",
                "-select_streams",
                "a",
                "-show_entries",
                "stream=index",
                "-of",
                "csv=p=0",
                str(video),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            return bool(result.stdout.strip())
    return "Audio:" in _ffmpeg_details(ffmpeg, video)


def _ffmpeg_details(ffmpeg: Path, video: Path) -> str:
    result = subprocess.run([str(ffmpeg), "-hide_banner", "-i", str(video)], check=False, capture_output=True, text=True)
    return result.stderr or ""


def render_export(
    video_bytes: bytes,
    video_name: str,
    project: dict,
    clip_bytes: dict[str, bytes],
    music_bytes: bytes | None = None,
    music_name: str = "music.wav",
) -> bytes:
    try:
        ensure_fonts()
    except Exception:
        pass
    ffmpeg = tool_path("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("FFmpeg를 찾지 못했습니다. exe 옆에 ffmpeg.exe를 두세요.")
    ffprobe = tool_path("ffprobe")

    work = Path(tempfile.mkdtemp(prefix="enjoy-video-"))
    try:
        suffix = Path(video_name).suffix or ".mp4"
        source = work / f"source{suffix}"
        source.write_bytes(video_bytes)
        duration = float(project.get("durationSec") or 0) or _probe_duration(ffmpeg, ffprobe, source)
        width = int(project.get("width") or 1920)
        height = int(project.get("height") or 1080)
        cues = project.get("subtitles") if isinstance(project.get("subtitles"), list) else []
        visible = project.get("subtitleVisible", True)
        background = project.get("subtitleBackground", True)
        speed = _parse_speeds(project, duration)
        ass_path = work / "subtitles.ass"
        _write_ass(
            ass_path,
            _remap_cues(cues, speed),
            width,
            height,
            bool(True if background is None else background),
        )
        burn_subtitles = bool(True if visible is None else visible) and bool(cues)

        voice_clips = project.get("voiceClips") if isinstance(project.get("voiceClips"), list) else []
        clip_paths: list[tuple[float, float, Path]] = []
        for index, clip in enumerate(voice_clips):
            clip_id = str(clip.get("id", ""))
            payload = clip_bytes.get(clip_id)
            if payload is None:
                raise RuntimeError(f"음성 클립 {clip_id} 파일이 없습니다.")
            clip_path = work / f"voice-{index}.wav"
            clip_path.write_bytes(payload)
            clip_paths.append((float(clip.get("startSec", 0)), float(clip.get("durationSec", 0)), clip_path))

        music: tuple[Path, float] | None = None
        if music_bytes:
            music_path = work / f"music{Path(music_name).suffix or '.wav'}"
            music_path.write_bytes(music_bytes)
            music = (music_path, _music_volume(project))

        output = work / "output.mp4"
        _run_ffmpeg(
            ffmpeg,
            source,
            output,
            duration,
            _has_audio(ffmpeg, ffprobe, source),
            clip_paths,
            ass_path if burn_subtitles else None,
            music,
            _unit_volume(project, "videoVolume", 1),
            speed,
        )
        return output.read_bytes()
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _unit_volume(project: dict, key: str, default: float) -> float:
    try:
        value = float(project.get(key, default))
    except (TypeError, ValueError):
        value = default
    return max(0.0, min(1.0, value))


def _music_volume(project: dict) -> float:
    return _unit_volume(project, "musicVolume", 0.4)


def _parse_speeds(project: dict, duration: float) -> list[tuple[float, float, float]]:
    raw = project.get("speedRanges")
    if not isinstance(raw, list) or duration <= 0.1:
        return []
    parsed: list[tuple[float, float, float]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            start = float(item.get("startSec", 0))
            end = float(item.get("endSec", 0))
            rate = float(item.get("rate", 1))
        except (TypeError, ValueError):
            continue
        start = max(0.0, min(start, duration))
        end = max(0.0, min(end, duration))
        rate = min(8.0, rate)
        if rate <= 1.01 or end <= start + 0.05:
            continue
        parsed.append((start, end, rate))
    parsed.sort(key=lambda item: (item[0], item[1]))
    kept: list[tuple[float, float, float]] = []
    cursor = 0.0
    for start, end, rate in parsed:
        start = max(start, cursor)
        if end <= start + 0.05:
            continue
        kept.append((start, end, rate))
        cursor = end
    return kept


def _source_to_output(time: float, speeds: list[tuple[float, float, float]] | None) -> float:
    value = max(0.0, time)
    if not speeds:
        return value
    removed = 0.0
    for start, end, rate in speeds:
        if value <= start:
            return value - removed
        span = end - start
        compressed = span / rate
        if value < end:
            return start - removed + (value - start) / rate
        removed += span - compressed
    return value - removed


def _remap_cues(cues: list[dict], speeds: list[tuple[float, float, float]] | None) -> list[dict]:
    if not speeds:
        return cues
    remapped: list[dict] = []
    for cue in cues:
        start = _source_to_output(float(cue.get("startSec", 0)), speeds)
        end = _source_to_output(float(cue.get("endSec", 0)), speeds)
        if end < start + 0.05:
            end = start + 0.05
        remapped.append({**cue, "startSec": start, "endSec": end})
    return remapped


def _atempo_chain(rate: float) -> str:
    if rate <= 1.001:
        return ""
    parts: list[str] = []
    remain = rate
    while remain > 2.0 + 1e-6:
        parts.append("atempo=2.0")
        remain /= 2.0
    parts.append(f"atempo={max(0.5, remain):.4f}")
    return ",".join(parts)


def _branch(filters: list[str], src: str, count: int, kind: str, prefix: str) -> list[str]:
    if count <= 1:
        return [src]
    labels = [f"[{prefix}{index}]" for index in range(count)]
    filters.append(f"{src}{kind}={count}{''.join(labels)}")
    return labels


def _speed_cuts(duration: float, speeds: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    cuts: list[tuple[float, float, float]] = []
    cursor = 0.0
    for start, end, rate in speeds:
        if start >= duration - 0.001:
            break
        end = min(end, duration)
        if start > cursor + 0.05:
            cuts.append((cursor, start, 1.0))
        if end > start + 0.05:
            cuts.append((start, end, rate))
            cursor = end
    if duration > cursor + 0.05:
        cuts.append((cursor, duration, 1.0))
    return cuts


def _voice_pieces(
    origin: float, length: float, speeds: list[tuple[float, float, float]] | None
) -> list[tuple[float, float, float, float]]:
    """파일 안 시작·끝, 배속, 출력 타임라인 시작."""
    if length <= 0.03:
        return []
    end_at = origin + length
    if not speeds:
        return [(0.0, length, 1.0, origin)]
    pieces: list[tuple[float, float, float, float]] = []
    for cut_start, cut_end, rate in _speed_cuts(end_at, speeds):
        left = max(origin, cut_start)
        right = min(end_at, cut_end)
        if right - left <= 0.03:
            continue
        pieces.append((left - origin, right - origin, rate, _source_to_output(left, speeds)))
    return pieces


def _run_ffmpeg(
    ffmpeg: Path,
    source: Path,
    output: Path,
    duration: float,
    has_audio: bool,
    clips: list[tuple[float, float, Path]],
    ass_path: Path | None,
    music: tuple[Path, float] | None = None,
    video_volume: float = 1,
    speed: list[tuple[float, float, float]] | None = None,
) -> None:
    command = [str(ffmpeg), "-y", "-i", str(source)]
    for _start, _length, path in clips:
        command.extend(["-i", str(path)])
    if music is not None:
        command.extend(["-i", str(music[0])])

    filters: list[str] = []
    audio_labels: list[str] = []
    source_volume = max(0.0, min(1.0, video_volume))
    out_duration = _source_to_output(duration, speed)
    video_label = "[0:v]"
    if speed:
        cuts = _speed_cuts(duration, speed)
        sources = _branch(filters, "[0:v]", len(cuts), "split", "sv")
        video_parts: list[str] = []
        for index, (cut_start, cut_end, rate) in enumerate(cuts):
            tempo = f"setpts=(PTS-STARTPTS)/{rate:.4f}" if rate > 1.001 else "setpts=PTS-STARTPTS"
            filters.append(f"{sources[index]}trim=start={cut_start:.3f}:end={cut_end:.3f},{tempo}[sv{index}o]")
            video_parts.append(f"[sv{index}o]")
        filters.append(f"{''.join(video_parts)}concat=n={len(video_parts)}:v=1:a=0[vcat]")
        video_label = "[vcat]"
    if has_audio and speed:
        cuts = _speed_cuts(duration, speed)
        sources = _branch(filters, "[0:a]", len(cuts), "asplit", "sa")
        audio_parts: list[str] = []
        for index, (cut_start, cut_end, rate) in enumerate(cuts):
            tempo = _atempo_chain(rate)
            chain = f"atrim=start={cut_start:.3f}:end={cut_end:.3f},asetpts=PTS-STARTPTS,volume={source_volume:.3f}"
            if tempo:
                chain += f",{tempo}"
            filters.append(
                f"{sources[index]}aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,{chain}[sa{index}o]"
            )
            audio_parts.append(f"[sa{index}o]")
        filters.append(f"{''.join(audio_parts)}concat=n={len(audio_parts)}:v=0:a=1[base]")
    elif has_audio:
        filters.append(
            f"[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,volume={source_volume:.3f}[base]"
        )
    else:
        filters.append(
            f"anullsrc=channel_layout=stereo:sample_rate=48000,atrim=0:{out_duration:.3f},asetpts=PTS-STARTPTS,volume={source_volume:.3f}[base]"
        )
    audio_labels.append("[base]")
    for index, (start, length, _path) in enumerate(clips, start=1):
        pieces = _voice_pieces(start, length if length > 0 else 86_400, speed if length > 0 else [])
        if len(pieces) > 1:
            filters.append(f"[{index}:a]asplit={len(pieces)}" + "".join(f"[vp{index}_{piece}]" for piece in range(len(pieces))))
        for piece_index, (file_start, file_end, rate, output_at) in enumerate(pieces):
            src = f"[vp{index}_{piece_index}]" if len(pieces) > 1 else f"[{index}:a]"
            delay = max(0, int(round(output_at * 1000)))
            tempo = _atempo_chain(rate)
            chain = (
                f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"atrim=start={file_start:.3f}:end={file_end:.3f},asetpts=PTS-STARTPTS"
            )
            if tempo:
                chain += f",{tempo}"
            chain += f",adelay={delay}|{delay}"
            label = f"[a{index}_{piece_index}]"
            filters.append(f"{src}{chain}{label}")
            audio_labels.append(label)

    if music is not None:
        music_index = 1 + len(clips)
        volume = max(0.0, min(1.0, music[1]))
        if not speed:
            filters.append(
                f"[{music_index}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"volume={volume:.3f},atrim=0:{duration:.3f},asetpts=PTS-STARTPTS[bgm]"
            )
            audio_labels.append("[bgm]")
        else:
            cuts = [
                (cut_start, cut_end, rate)
                for cut_start, cut_end, rate in _speed_cuts(duration, speed)
                if cut_end - cut_start > 0.05
            ]
            sources = _branch(filters, f"[{music_index}:a]", len(cuts), "asplit", "mb")
            for index, (cut_start, cut_end, rate) in enumerate(cuts):
                tempo = _atempo_chain(rate)
                delay = max(0, int(round(_source_to_output(cut_start, speed) * 1000)))
                chain = (
                    f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                    f"atrim=start={cut_start:.3f}:end={cut_end:.3f},asetpts=PTS-STARTPTS,volume={volume:.3f}"
                )
                if tempo:
                    chain += f",{tempo}"
                chain += f",adelay={delay}|{delay}"
                filters.append(f"{sources[index]}{chain}[bgm{index}]")
                audio_labels.append(f"[bgm{index}]")

    mix = "".join(audio_labels)
    filters.append(
        f"{mix}amix=inputs={len(audio_labels)}:duration=first:dropout_transition=0:normalize=0[aout]"
    )

    maps = []
    if ass_path is not None:
        fonts = _escape_filter_path(fonts_dir())
        subs = _escape_filter_path(ass_path)
        filters.append(f"{video_label}subtitles='{subs}':fontsdir='{fonts}'[vout]")
        maps.extend(["-map", "[vout]"])
    elif video_label == "[vcat]":
        maps.extend(["-map", "[vcat]"])
    else:
        maps.extend(["-map", "0:v:0"])
    maps.extend(["-map", "[aout]"])

    command.extend(
        [
            "-filter_complex",
            ";".join(filters),
            *maps,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(output),
        ]
    )
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode != 0 or not output.exists():
        detail = (result.stderr or result.stdout or "FFmpeg 실패").strip()
        raise RuntimeError(detail[-1200:])


def parse_project(raw: str) -> dict:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        raise RuntimeError("프로젝트 JSON을 읽지 못했습니다.") from error
    if not isinstance(data, dict):
        raise RuntimeError("프로젝트 형식이 올바르지 않습니다.")
    return data
