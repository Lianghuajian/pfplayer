# pfplayer

Windows 首版原型提供日语视频本地听译工具。播放器界面尚在规划中。

## 使用

把一个本地视频拖到「生成字幕.cmd」上。默认读取第一条音轨，生成同名 .zh-CN.srt、.ja.srt 和 .dual.srt。已有同名字幕会停止导出。请使用可写且支持硬链接的本地目录，例如 NTFS。可用 VLC 加载字幕。

## 新环境

安装 Python 3.13 和 FFmpeg，将 ffmpeg 加入 PATH。在项目根目录运行 PowerShell 命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_models.py
.\.venv\Scripts\python.exe subtitles.py "D:\Videos\sample.mp4" --track 0
```

初始化联网获取 Whisper base 和 NLLB 600M INT8。模型准备后本地处理。音轨从 0 编号。默认 CPU，实验性 --device cuda 仅针对识别，需另有兼容的 CUDA 运行库。翻译在 CPU 完成。整片处理会临时保存单声道音频并载入内存，建议先用短片验证。字幕为机器推断，请核对专名和语义。

## Windows 播放预览版

双击 PFPlayer.cmd 或将视频拖到它上面。打开日语视频后点击「生成中文字幕」，等待后台整片处理结束。默认用 CUDA 识别，CPU 翻译。下拉选择中文、日文、双语或关闭。导出只写新文件。缓存位于 build/subs，按路径、大小、修改时间、音轨序号和模型方案区分。当前没有隐私模式，缓存保留在本机。

本机已装好依赖。新机器按上文准备环境，并从 https://github.com/shinchiro/mpv-winbuild-cmake/releases/tag/20261210 获取 mpv-dev-x86_64-20261210-git-afd386480c.7z，核对 SHA256 9f7cb0c52e4e1297aa5ab2e33fe59273b81646a8d93b9361042d8d4c875d3af5 后解出 libmpv-2.dll 到 models/。预览版使用 PySide6，C++/QML 主程序尚未实现。

点击顶部「对白速览」即可从日语音轨生成中文字幕并按时间段摘选原句，点击摘录跳转。已有内置听译缓存时直接复用。当前没有剧情推理、画面分析或外部字幕摘要。Windows 启动器依赖项目目录和虚拟环境，在项目根目录运行 .\register.ps1 可重新编译并注册当前用户的打开方式。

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

先验证命令行听译。界面入口为 `python player.py`，Qt 窗口嵌入 libmpv 的方式仅在 Windows 上验证过，macOS 仍需验证视频输出、动态库加载和快捷键。需求见 [.scratch/local-playback/spec.md](.scratch/local-playback/spec.md)。
