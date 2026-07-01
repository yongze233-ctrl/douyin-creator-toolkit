"""评论自动回复完整流程入口。"""
import importlib.util
import sys
from pathlib import Path

_src_dir = Path(__file__).resolve().parent
_root = _src_dir.parents[2]
sys.path.insert(0, str(_root))

# 用 importlib 加载数字开头模块目录中的脚本
_modules = {}
for name in ["generate_replies", "send_replies", "export_comments"]:
    spec = importlib.util.spec_from_file_location(name, _src_dir / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    _modules[name] = mod


def main():
    import argparse
    parser = argparse.ArgumentParser(description="抖音评论自动回复")
    parser.add_argument("--export", action="store_true", help="导出评论")
    parser.add_argument("--generate", action="store_true", help="生成回复文案")
    parser.add_argument("--send", action="store_true", help="发送回复")
    parser.add_argument("--all", action="store_true", help="执行完整流程")
    parser.add_argument("--work-title", required=True, help="作品标题关键词")
    parser.add_argument("--max", type=int, default=None, help="最大处理评论数")
    parser.add_argument("--headless", action="store_true", help="无头模式")
    parser.add_argument("--dry-run", action="store_true", help="发送前演练，不真正发送")
    args = parser.parse_args()

    if not (args.export or args.generate or args.send or args.all):
        print("请指定 --export / --generate / --send 之一，或 --all")
        return

    if args.export or args.all:
        print("\n=== 1/3 导出评论 ===")
        _modules["export_comments"].export_comments(
            args.work_title, headless=args.headless
        )

    if args.generate or args.all:
        print("\n=== 2/3 生成回复文案 ===")
        _modules["generate_replies"].fill_unreplied_comments(limit=args.max)

    if args.send or args.all:
        print("\n=== 3/3 发送回复 ===")
        _modules["send_replies"].send_replies_for_work(
            args.work_title, max_replies=args.max, headless=args.headless, dry_run=args.dry_run
        )


if __name__ == "__main__":
    main()
