# PFPlayer 开发与测试

桌面预览版由 Python、PySide6 QWidget 和 libmpv 实现。QML 是独立布局参考。Windows 安装方法见 [项目首页](../README.md)。

## Windows 回归

在仓库根目录运行以下命令，需要可用的 FFmpeg、libmpv 和 Qt 桌面会话。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

## 命令行听译

把视频拖到「生成字幕.cmd」上，或用项目 Python 运行 `subtitles.py video.mp4 --track 0 --device cpu`。默认选择第一条音轨，中文生成简体中文 SRT，日语生成原文、简中和双语字幕。不覆盖同名目标。命令行使用快译，精译在界面里选择。

## 本地电影精译

在「全文字幕」中切换，或者用右键菜单导入 UTF-8 日文 SRT。本地 HY-MT 初译与 Qwen 校译按批次串行执行，没有 HY-MT 时两轮都用 Qwen。以原字幕行号绑定时间轴，保留不同版本的缓存。模型输出不可信，需做编号、重复和数字检查。程序仅按字幕文本解析结果，不执行生成内容。

## macOS 接续开发

当前代码是 Python 预览版。准备 Python 3.13、FFmpeg 和 mpv 后，在仓库根目录运行以下命令。模型需要重新下载，个人视频和本地缓存不随 Git 同步。

```sh
brew install python@3.13 ffmpeg mpv
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python setup_models.py
python subtitles.py "/path/to/video.mp4" --device cpu
```

先验证命令行听译。界面入口为 `python player.py`，Qt 窗口嵌入 libmpv 的方式仅在 Windows 上验证过，macOS 仍需验证视频输出、动态库加载和快捷键。需求见 [.scratch/local-playback/spec.md](../.scratch/local-playback/spec.md)。

## 中文识别回归

新生成的中文字幕在稳定宽带噪声较强时尝试降噪。降噪与原音产生等长且不同的词序列时，侧栏用 ◇ 标记有分歧的句子。单击跳转回听，右键选择版本或手改。两路也可能同时出错。已生成的旧缓存不会被覆盖。

在 Windows 项目根目录运行 .\make_speech.ps1 和 .\.venv\Scripts\python.exe benchmark_zh.py。需要系统安装脚本指定的三种语音。比较 12 句 × 3 种声线的清晰与加噪语音，忽略标点和空格并统一十点的数字写法。该测试仅评估识别器，不覆盖语种判断、长视频断句或翻译。
