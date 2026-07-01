# 03 爆款视频采集

> 采集爆款视频并提取文案，为 AI 选题建议提供素材。

## 状态

✅ **已完成（简化版）**

## 方案

本模块采用**手动导入 + ASR 文案提取**的轻量方案，避免抖音反爬不稳定因素影响。

支持两种输入方式：

1. **视频文件**：将 `.mp4/.mov/.mkv/.webm` 放入 `inputs/`，自动提取音频并用 Whisper ASR 转文字
2. **纯文本文案**：放入同名 `.json` 元数据 + `.txt` 文案，直接入库

## 目录结构

```
modules/03-trending-collector/
├── inputs/           # 放入待分析的视频/文案
│   ├── sample1.json  # 元数据：标题、作者、点赞、话题等
│   ├── sample1.txt   # 视频文案
│   └── sample1.mp4   # 视频文件（可选）
├── outputs/          # ASR 中间音频/结果
└── src/              # 处理脚本
```

## 使用方式

```bash
# 1. 准备数据到 inputs/ 目录
# 2. 运行采集
python main.py trending
```

## ASR 配置

编辑 `config/config.yaml`：

```yaml
trending:
  asr_provider: "faster-whisper"  # faster-whisper / whisper / none
  asr_model: "base"               # tiny/base/small/medium/large
```

依赖安装：

```bash
pip install faster-whisper
# 或
pip install openai-whisper
```

同时需要安装 ffmpeg 并加入 PATH。
