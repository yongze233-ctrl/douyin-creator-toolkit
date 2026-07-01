"""抖音创作者工具包 · 统一入口。"""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src.config import get_config, load_config
from src.database import init_db


def _load_module(module_path: Path):
    """用 importlib 加载任意路径的 Python 模块（兼容数字开头目录名）。"""
    name = module_path.stem
    spec = importlib.util.spec_from_file_location(name, module_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def cmd_init():
    """初始化数据库。"""
    print("🗄️ 初始化数据库...")
    init_db()
    print("✅ 数据库初始化完成")


def cmd_export():
    """运行 01 数据导出。"""
    script = ROOT / "modules" / "01-data-export" / "src" / "douyin_hourly.py"
    print("📊 运行数据导出...")
    subprocess.run([sys.executable, str(script)], check=False)


def cmd_reply_export(work_title: str, headless: bool = False):
    """导出评论。"""
    mod = _load_module(ROOT / "modules" / "02-comment-reply" / "src" / "export_comments.py")
    mod.export_comments(work_title, headless=headless)


def cmd_reply_generate(work_title: str = "", limit: int | None = None):
    """生成回复文案。"""
    mod = _load_module(ROOT / "modules" / "02-comment-reply" / "src" / "generate_replies.py")
    mod.fill_unreplied_comments(work_title=work_title, limit=limit)


def cmd_reply_send(work_title: str, max_replies: int | None = None, headless: bool = False):
    """发送回复。"""
    mod = _load_module(ROOT / "modules" / "02-comment-reply" / "src" / "send_replies.py")
    mod.send_replies_for_work(work_title, max_replies=max_replies, headless=headless)


def cmd_reply_all(work_title: str, max_replies: int | None = None, headless: bool = False):
    """评论回复完整流程。"""
    cmd_reply_export(work_title, headless)
    cmd_reply_generate(work_title=work_title, limit=max_replies)
    cmd_reply_send(work_title, max_replies=max_replies, headless=headless)


def cmd_trending():
    """运行 03 爆款采集。"""
    mod = _load_module(ROOT / "modules" / "03-trending-collector" / "src" / "run_trending.py")
    mod.main()


def cmd_advise(persona: str | None = None, dry_run: bool = False):
    """运行 04 素材分析。"""
    mod = _load_module(ROOT / "modules" / "04-content-advisor" / "src" / "advisor.py")
    advisor = mod.ContentAdvisor()
    advisor.run(persona=persona, dry_run=dry_run)


def cmd_web():
    """启动前端服务。"""
    mod = _load_module(ROOT / "src" / "web.py")
    mod.main()


def cmd_all(persona: str | None = None):
    """一键运行核心闭环（导出数据 + 爆款采集 + 素材分析）。"""
    cmd_export()
    cmd_trending()
    cmd_advise(persona=persona)


def print_help():
    print("""
抖音创作者工具包 · 统一入口

用法：python main.py <命令> [选项]

命令：
  init                    初始化数据库
  export                  运行 01 数据导出
  reply-export --work-title <关键词>
                          导出评论
  reply-generate [--work-title <关键词>] [--max N]
                          生成回复文案
  reply-send --work-title <关键词> [--max N]
                          发送回复
  reply-all --work-title <关键词> [--max N]
                          评论回复完整流程
  trending                运行 03 爆款采集
  advise [--persona 人设] [--dry-run]
                          运行 04 素材分析
  all [--persona 人设]    一键运行核心闭环
  web                     启动前端展示页面
""")


def main():
    import argparse
    parser = argparse.ArgumentParser(
        description="抖音创作者工具包",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("command", choices=[
        "init", "export", "reply-export", "reply-generate", "reply-send",
        "reply-all", "trending", "advise", "all", "web", "help",
    ], help="要执行的命令")
    parser.add_argument("--work-title", default="", help="作品标题关键词")
    parser.add_argument("--max", type=int, default=None, help="最大处理数量")
    parser.add_argument("--headless", action="store_true", help="浏览器无头模式")
    parser.add_argument("--persona", default=None, help="账号人设")
    parser.add_argument("--dry-run", action="store_true", help="不写入数据库")
    args = parser.parse_args()

    # 确保配置已加载
    load_config()

    if args.command == "help":
        print_help()
    elif args.command == "init":
        cmd_init()
    elif args.command == "export":
        cmd_export()
    elif args.command == "reply-export":
        cmd_reply_export(args.work_title, args.headless)
    elif args.command == "reply-generate":
        cmd_reply_generate(args.work_title, args.max)
    elif args.command == "reply-send":
        cmd_reply_send(args.work_title, args.max, args.headless)
    elif args.command == "reply-all":
        cmd_reply_all(args.work_title, args.max, args.headless)
    elif args.command == "trending":
        cmd_trending()
    elif args.command == "advise":
        cmd_advise(args.persona, args.dry_run)
    elif args.command == "all":
        cmd_all(args.persona)
    elif args.command == "web":
        cmd_web()


if __name__ == "__main__":
    main()
