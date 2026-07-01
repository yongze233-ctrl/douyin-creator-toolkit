"""爆款视频文案提取：支持 ASR 语音转文字和手动文本导入。"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from src.config import get_config


def _find_files(inputs_dir: Path, extensions: tuple) -> list[Path]:
    """查找指定扩展名的文件。"""
    if not inputs_dir.exists():
        return []
    files = []
    for ext in extensions:
        files.extend(inputs_dir.glob(f"*{ext}"))
    return sorted(files)


def extract_with_faster_whisper(audio_path: Path, model: str = "base") -> str:
    """使用 faster-whisper 提取字幕文本。"""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise ImportError(
            "未安装 faster-whisper，请先执行：pip install faster-whisper"
        )

    print(f"🎙️ 正在用 faster-whisper ({model}) 识别: {audio_path.name}")
    whisper = WhisperModel(model, device="cpu", compute_type="int8")
    segments, _ = whisper.transcribe(str(audio_path), language="zh", beam_size=5)
    texts = [seg.text.strip() for seg in segments if seg.text.strip()]
    return "\n".join(texts)


def extract_with_openai_whisper(audio_path: Path, model: str = "base") -> str:
    """使用 openai-whisper 提取字幕文本。"""
    try:
        import whisper
    except ImportError:
        raise ImportError("未安装 openai-whisper，请先执行：pip install openai-whisper")

    print(f"🎙️ 正在用 openai-whisper ({model}) 识别: {audio_path.name}")
    w = whisper.load_model(model)
    result = w.transcribe(str(audio_path), language="zh")
    return result.get("text", "").strip()


def extract_audio(video_path: Path, output_dir: Path) -> Path:
    """用 ffmpeg 从视频中提取音频。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    audio_path = output_dir / f"{video_path.stem}.wav"
    cmd = [
        "ffmpeg", "-y", "-i", str(video_path),
        "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
        str(audio_path),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return audio_path


def extract_transcript(video_path: Path, provider: str | None = None, model: str | None = None) -> str:
    """提取视频文案：先提取音频，再 ASR。"""
    cfg = get_config().trending
    provider = provider or cfg.get("asr_provider", "faster-whisper")
    model = model or cfg.get("asr_model", "base")

    if provider == "none":
        return ""

    outputs_dir = Path(cfg.get("outputs_dir"))
    audio_path = outputs_dir / "audio" / f"{video_path.stem}.wav"
    audio_path.parent.mkdir(parents=True, exist_ok=True)

    # 复用已有音频
    if not audio_path.exists():
        try:
            extract_audio(video_path, audio_path.parent)
        except FileNotFoundError:
            print("⚠️ 未安装 ffmpeg，请从 https://ffmpeg.org/download.html 下载并加入 PATH")
            return ""

    if provider == "faster-whisper":
        return extract_with_faster_whisper(audio_path, model)
    if provider == "whisper":
        return extract_with_openai_whisper(audio_path, model)
    raise ValueError(f"不支持的 ASR provider: {provider}")


def read_manual_text(video_id: str, inputs_dir: Path) -> str:
    """读取手动放置的 .txt 文案文件。"""
    txt_path = inputs_dir / f"{video_id}.txt"
    if txt_path.exists():
        return txt_path.read_text(encoding="utf-8").strip()
    return ""


def process_video(video_path: Path, inputs_dir: Path) -> dict:
    """处理单个视频：返回包含元信息和文案的字典。"""
    video_id = video_path.stem
    metadata_path = inputs_dir / f"{video_id}.json"

    meta = {}
    if metadata_path.exists():
        try:
            meta = json.loads(metadata_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(f"⚠️ 元数据解析失败: {metadata_path}")

    # 优先手动文案，其次 ASR
    transcript = read_manual_text(video_id, inputs_dir)
    if not transcript:
        transcript = extract_transcript(video_path)

    return {
        "video_id": video_id,
        "title": meta.get("title", video_path.stem),
        "author": meta.get("author", ""),
        "likes": meta.get("likes", 0),
        "comments": meta.get("comments", 0),
        "shares": meta.get("shares", 0),
        "plays": meta.get("plays", 0),
        "hashtags": meta.get("hashtags", []),
        "description": meta.get("description", ""),
        "transcript": transcript,
    }


def run_import() -> list[dict]:
    """入口：扫描 inputs 目录，处理所有视频。"""
    cfg = get_config().trending
    inputs_dir = Path(cfg.get("inputs_dir"))
    inputs_dir.mkdir(parents=True, exist_ok=True)

    video_files = _find_files(inputs_dir, (".mp4", ".mov", ".mkv", ".webm"))
    if not video_files:
        print(f"⚠️ 未在 {inputs_dir} 找到视频文件")
        # 兜底：尝试读取仅有 .txt 文案的条目
        txt_files = _find_files(inputs_dir, (".txt",))
        results = []
        for txt in txt_files:
            if (inputs_dir / f"{txt.stem}.json").exists():
                meta = json.loads((inputs_dir / f"{txt.stem}.json").read_text(encoding="utf-8"))
                meta["video_id"] = txt.stem
                meta["transcript"] = txt.read_text(encoding="utf-8").strip()
                results.append(meta)
        return results

    results = []
    for video in video_files:
        print(f"📥 处理: {video.name}")
        results.append(process_video(video, inputs_dir))
    return results


if __name__ == "__main__":
    run_import()
