<p align="center">
  <img src="assets/pf.svg" width="84" alt="PFPlayer">
</p>

<h1 align="center">PFPlayer</h1>

<p align="center"><strong>记得一句台词，就能找到那场戏。</strong></p>

<p align="center">
  Windows 桌面预览版 · 本地视频 · 日中字幕 · 离线 AI
</p>

<p align="center">
  <a href="#start">开始使用</a>　·　<a href="#translate">日语电影精译</a>　·　<a href="#chapters">章节导航</a>　·　<a href="#keys">快捷键</a>
</p>

![PFPlayer 影院界面，播放时间轴上蓝色节点代表可跳转的章节](docs/screenshots/player.jpg)

PFPlayer 是一款为本地电影设计的桌面播放器。打开一部没有中文字幕的日语电影，点 **全文字幕** 就能开始听译。想重看一句对白，搜中文或日文，点那一行就能回到原声。想安静看完电影，移开鼠标，控件会在 3 秒后淡出。

**视频、字幕和模型都留在本机。** 首次安装需要联网下载依赖与模型，之后无需账号、API Key 或按次付费。

<a id="translate"></a>
## 日语电影，先看懂，再细读

![电影精译界面，中文译文下方保留日语原句，当前对白高亮显示](docs/screenshots/translation.jpg)

| 你手里的素材 | 怎么看 |
| --- | --- |
| 只有日语原声 | 打开 **全文字幕**，自动识别语言并生成快译。整片字幕就绪后，可切换到 **电影精译**。 |
| 已有日文字幕 | 右键画面，选择 **导入日文 SRT 并精译…**，打开 UTF-8 SRT。直接使用原台词和时间轴，跳过语音识别。 |
| 想对照原文 | 精译侧栏逐句显示中文和日文。画面上可通过 **字幕语言** 选择中文、日文、双语或关闭。 |
| 想带走字幕 | 点侧栏右上角的下载图标。SRT 保留时间轴，TXT 和 Markdown 适合整理对白与章节。 |

**精译是可选的。** 快译用 NLLB，适合先看起来。电影精译按批次读取前后文，安装 HY-MT 后由它初译，再交给 Qwen 校译。只装了 Qwen 时，同样可以完成两轮处理。精译期间仍可看原有字幕，点左侧选项即可取消或切回。精译结果单独缓存，不覆盖原文件。

> **实测对白**　「お姉さん、明日は来ないでください。」→「姐姐，明天别来了。」<br>
> 「切符は2枚しかありません。」→「只有两张票。」

播放器检查行号、数字、部分否定句和异常重复。缺行会重试，仍未通过的句子标记 **◇** 并保留快译或日文原句。人名、方言、主语省略和背景噪声仍可能造成错误。点击回听，右键校对中文。已有准确日文 SRT 时，优先用它。

<a id="chapters"></a>
## 一眼看懂这一段在讲什么

![AI 内容总结界面，上方是核心摘要，下方的每张章节卡片均可点击跳转](docs/screenshots/chapters.jpg)

**内容总结** 从中文字幕提炼事件、人物关系和章节。每章的起点来自实际字幕时间。把鼠标移到时间轴上的蓝点，可以看到画面预览和章节说明。点击章节卡片直接播放。

侧栏可在 **分屏** 和 **悬浮覆盖** 之间切换。摘要只依据对白，无法解释无声画面。没装总结模型时仍能浏览关键对白。

<sub>界面图使用 PFPlayer 的实际 Qt 控件、原创示例画面和虚构对白合成。精译页展示本机模型输出，章节与时间轴为布局演示。</sub>

## 观影时，留下需要的东西

- **时间轴预览**　鼠标悬停显示缩略帧，拖动时主画面继续播放，松手再定位。
- **原画随时可回**　人物模式柔和降噪，电影模式增强细节。低分辨率视频满足条件时启用神经网络超分，负载升高时自动降档。
- **连续看本地文件**　上一项和下一项按同目录文件名自然排序。支持 1–8 倍速、旋转、置顶和画中画。

<a id="start"></a>
## 开始使用 · Windows x64

目前提供 **源码预览版**。只想播放视频，完成前两步即可。完整离线 AI 工作流在 RTX 4080 SUPER 16 GB、32 GB 内存的 Windows 机器上验证过，这不是最低配置要求。

### 1. 准备运行环境

安装 [Python 3.13](https://www.python.org/downloads/)、[Git](https://git-scm.com/downloads) 和 [FFmpeg](https://ffmpeg.org/download.html)，确保终端能找到 `ffmpeg`。

```powershell
git clone https://github.com/Lianghuajian/pfplayer.git
cd pfplayer
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
New-Item -ItemType Directory -Force models
```

### 2. 放入 libmpv，启动播放器

从 [Windows libmpv 构建页](https://github.com/shinchiro/mpv-winbuild-cmake/releases/tag/20261210) 下载 `mpv-dev-x86_64-20261210-git-afd386480c.7z`。将其中的 DLL 解压到 **`models/libmpv-2.dll`**。

<details>
<summary>查看此版压缩包的 SHA-256</summary>

```text
9f7cb0c52e4e1297aa5ab2e33fe59273b81646a8d93b9361042d8d4c875d3af5
```

</details>

双击 **PFPlayer.cmd**，将本地视频拖进窗口。可选运行 `.\register.ps1` 编译启动器、添加开始菜单快捷方式并注册「打开方式」。启动器仍依赖项目目录和虚拟环境。

### 3. 按需安装离线模型

```powershell
# 语音识别、快速翻译、Qwen 总结与校译、画质增强
.\.venv\Scripts\python.exe setup_models.py

# 可选：增加 HY-MT 日中专用初译模型，约 4.6 GB
.\.venv\Scripts\python.exe -c "from setup_qwen import install_translation; install_translation()"
```

- **只翻现成日文 SRT**　可用 `setup_qwen.py` 代替 `setup_models.py`，再按需安装 HY-MT。Qwen 权重约 5 GB。
- **只装画质增强**　运行 `.\.venv\Scripts\python.exe quality.py`。超分仅在双轴放大超过 1.3 倍且性能预算允许时生效。
- **硬件与耗时**　Windows 界面的自动听译需要可用的 NVIDIA CUDA 环境。Qwen 与 HY-MT 通过 llama.cpp 的 Vulkan 后端运行。长片需先提取整条音轨，精译也可能耗时较长。建议先试一段短片。
- **本地数据**　模型存放在 `models/`，字幕、导入副本、精译与总结缓存保存在 `build/subs/`，不会随关闭窗口自动清除。项目目录应可写并支持硬链接，建议使用 NTFS。

<a id="keys"></a>
## 常用快捷键

| 操作 | 按键 |
| --- | --- |
| 播放或暂停 | 单击画面 / `Space` |
| 全屏 / 退出全屏 | 双击画面 / `F` / `Esc` |
| 后退或前进 5 秒 | `←` / `→` |
| 调节音量 | 滚轮 / `↑` / `↓` |
| 开关画质增强 | `V` |
| 顺时针 / 逆时针 / 还原 | `R` / `Shift+R` / `Ctrl+R` |
| 打开文件 | `Ctrl+O` |

## 开发与反馈

[开发与测试](docs/development.md) · [Qt 界面与交互](docs/cinema/README.md) · [提交问题](https://github.com/Lianghuajian/pfplayer/issues)

反馈字幕问题时，提供时间点、原句、当前译文和期望译文即可。请勿提交私人影片或未经处理的缓存。

基于 Qt / PySide6、libmpv、FFmpeg、[faster-whisper](https://github.com/SYSTRAN/faster-whisper)、[SenseVoice](https://github.com/FunAudioLLM/SenseVoice)、[NLLB](https://huggingface.co/JustFrederik/nllb-200-distilled-600M-ct2-int8)、[Qwen3](https://huggingface.co/Qwen/Qwen3-8B-GGUF)、[HY-MT](https://huggingface.co/tencent/HY-MT1.5-7B-GGUF)、[llama.cpp](https://github.com/ggml-org/llama.cpp) 和 [FSRCNNX](https://github.com/igv/FSRCNN-TensorFlow)。第三方组件和模型各有独立许可，使用或分发前请查阅对应说明。
