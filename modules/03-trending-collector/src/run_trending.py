"""爆款采集模块入口。"""
import importlib.util
import sys
from pathlib import Path

_src_dir = Path(__file__).resolve().parent
_root = _src_dir.parents[2]
sys.path.insert(0, str(_root))


def main() -> None:
    """优先使用真实采集，失败后降级到本地导入。"""
    _spec_collect = importlib.util.spec_from_file_location(
        "collect_trending", _src_dir / "collect_trending.py"
    )
    _collect = importlib.util.module_from_spec(_spec_collect)
    sys.modules["collect_trending"] = _collect
    _spec_collect.loader.exec_module(_collect)

    try:
        print("🌐 正在从抖音采集爆款视频...")
        videos = _collect.collect_trending(max_per_keyword=10, headless=False)
        if videos:
            _spec_save = importlib.util.spec_from_file_location(
                "save_to_db", _src_dir / "save_to_db.py"
            )
            _save = importlib.util.module_from_spec(_spec_save)
            sys.modules["save_to_db"] = _save
            _spec_save.loader.exec_module(_save)
            count = _save.save_trending_videos(videos)
            print(f"✅ 成功采集并入库 {count} 条爆款视频")
            return
    except Exception as e:
        print(f"⚠️ 真实采集失败，降级到本地导入: {e}")

    _spec_extract = importlib.util.spec_from_file_location(
        "extract_transcript", _src_dir / "extract_transcript.py"
    )
    _extract = importlib.util.module_from_spec(_spec_extract)
    sys.modules["extract_transcript"] = _extract
    _spec_extract.loader.exec_module(_extract)

    _spec_save = importlib.util.spec_from_file_location(
        "save_to_db", _src_dir / "save_to_db.py"
    )
    _save = importlib.util.module_from_spec(_spec_save)
    sys.modules["save_to_db"] = _save
    _spec_save.loader.exec_module(_save)

    videos = _extract.run_import()
    if videos:
        count = _save.save_trending_videos(videos)
        print(f"✅ 从本地导入 {count} 条爆款视频")
    else:
        print("⚠️ 没有可导入的爆款视频")


if __name__ == "__main__":
    main()
