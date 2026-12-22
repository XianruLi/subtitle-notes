# 字幕笔记 · Subtitle Notes

把 **字幕 / 录音 / 视频** 变成结构化 Markdown 学习笔记。

> **English**: Turn SRT/WebVTT subtitles — or local audio/video — into AI-written Markdown
> study notes. Transcription runs **locally** (faster-whisper, CPU or CUDA); only the note
> writing calls the DeepSeek API. Windows desktop app + CLI, single-folder EXE build.

![演示](doc/demo.gif)

![任务页](doc/gui-tasks.png)

![新建任务页](doc/gui-new.png)

![任务进度：转录按时间轴推进，笔记按阶段推进](doc/gui-progress.png)

![在线视频页](doc/gui-online.png)

## 具体使用方法（4 步）

```powershell
# 1) 克隆 + 安装依赖
git clone https://github.com/XianruLi/subtitle-notes.git
cd subtitle-notes
pip install -r requirements.txt

# 2) 装 ffmpeg（转录和截图都要用；装过可跳过）
winget install Gyan.FFmpeg

# 3) 填 API Key
copy .env.example .env        # 编辑 .env，写 DEEPSEEK_API_KEY=sk-...

# 4) 把字幕 / 视频丢进 videos/，然后启动
start_gui.bat                 # 图形界面
python -m src.srt_daemon.main --scan   # 或者命令行扫一遍
```

笔记默认生成在 `output/<文件名>/` 下（可以改成跟着源文件走，见下）。

> **不想装 Python？** 直接下 Windows 便携版（解压即用，不用装依赖）：
> [Releases · v0.7.2](https://github.com/XianruLi/subtitle-notes/releases/tag/v0.7.2)
> —— 解压后双击 `SRTDaemon.exe`，第一次仍需自己填 `.env`。

## 三种入口，按场景选

| 输入类型 | 用哪个入口 | 为什么 |
|---|---|---|
| 只有字幕（srt / vtt） | **丢进监听目录**，全自动 | 零成本、秒级，唯一要判断的"类型"能自动识别 |
| 字幕 + 同名视频 | 同上，或「新建任务 → 本地字幕」 | 同名视频自动用于截图，**不会重新转录** |
| 录音 / 录像（会议、采访） | **新建任务 → 音频/视频→字幕** | 只有这里能指定**说话人数**、姓名映射、类型、模型 |
| 在线视频（B站 / YouTube） | **在线视频页** | 解析 → 选分P → 类型 → 出笔记，优先用平台字幕 |

> 监听目录**默认只处理字幕**（`transcribe.auto_transcribe_media: false`）：
> 长时间转录不应该由程序替你猜参数。想恢复全自动，把它设成 `true`。

## 能做什么

- **监听目录**：丢一个 `.srt` / `.vtt`，自动生成笔记；按课程 / 会议 / 访谈三套模板，
  并处理说话人（谁说的）
- **本地视频 / 录音**：GUI「新建任务」页选文件，指定说话人数 / 类型 / 模型后转录，
  勾选「转录后自动生成笔记」就能一步出笔记（本地 whisper + 说话人聚类）
- **截图**：AI 在"必须看到画面"的地方输出标记，程序用 ffmpeg 从视频抽帧插入笔记；
  **默认保持原片分辨率**（1080p → 1920×1080），并在标记后 0–6 秒内自动挑内容最丰富的一帧
- **笔记保存位置**：集中在 `output/`，或跟着字幕/视频所在文件夹走（`output.mode`）
- **在线视频（可选）**：B站 / YouTube / 抖音 链接直接出笔记，优先用平台字幕
- **桌面 GUI**：五个页面、深色模式、系统托盘、开机自启、任务进度与日志
- **EXE**：一键打包成单文件夹便携版，双击即用

## 笔记放在哪里

`config.yaml`：

```yaml
output:
  directory: "output/"    # 集中模式下的根目录
  mode: central           # central（默认）| source
```

| 模式 | 笔记落在 | 适合 |
|---|---|---|
| `central` | `output/<名字>/<名字>_笔记_日期.md` + `images/` | 统一管理 |
| `source` | `<字幕/视频所在文件夹>/<名字>/` + `images/` | 一个项目一个文件夹，笔记跟着走 |

界面也能改：**设置 → 路径 → 保存位置**。
在线视频（URL）的笔记永远写集中目录；状态文件始终在集中目录。

## 截图怎么来的

1. 有视频时，提示词会明确要求模型在"必须看画面"的地方输出
   `[[screenshot:HH:MM:SS]]`（张数按视频时长决定，时间戳必须照抄字幕）
2. 每个标记会在 **0/2/4/6/8 秒** 内取样几帧，用灰度方差挑**内容最丰富**的一帧
   （黑屏、淡入、空白幻灯片分数低），其余删掉
3. 图片按标记时间命名（`images/shot-000321.jpg`），重新生成笔记时旧图会自动清理
4. 视频来源优先级：**显式传入 > 转录 sidecar > 同目录同名视频**

**数量按视频时长自动决定**（不是机械等间隔截帧，模型仍自己挑值得看的时刻）：

```yaml
screenshots:
  dynamic_count: true   # 按时长决定张数
  per_minute: 0.5       # 20 分钟 → 10 张；90 分钟 → 45 张（再被上限截断）
  min_count: 3          # 短视频至少 3 张
  max_count: 40         # 每篇硬上限
  width: 0              # 0 = 原片分辨率
```

20 分钟的视频会要求模型输出 6–10 个标记；界面里也能改（设置 → 截图）。

> 视频文件名带语言后缀也能配对：`lecture.en.vtt` ↔ `lecture.mp4`。

## 快速开始（Windows）

**要求**：Python 3.10+（测试于 3.13）、ffmpeg、一个 DeepSeek API Key

1. 安装依赖

   ```powershell
   pip install -r requirements.txt
   ```

2. 安装 ffmpeg（转录和截图都要用）

   ```powershell
   winget install Gyan.FFmpeg
   ```

3. 配置 API Key

   ```powershell
   copy .env.example .env
   # 编辑 .env，填入 DEEPSEEK_API_KEY=sk-...
   ```

4. 放一个字幕到 `videos/` 目录

5. 启动

   ```powershell
   # 图形界面（也可以双击 start_gui.bat）
   python -m src.srt_daemon.app

   # 或者命令行扫一遍
   python -m src.srt_daemon.main --scan
   ```

6. 笔记生成在 `output/<字幕名>/` 下

> 默认配置 `config.yaml` 用**相对路径**（`videos/`、`output/`、`logs/`），
> 想用别的目录直接改它即可。

## 模型与速度

转录在本地运行，速度取决于 CPU / GPU：

| 模型 | 参数 | CPU（8 线程 int8） | GPU（RTX 5070 等） |
|------|------|--------------------|---------------------|
| small | 244M | 约 0.6× 音频时长 | 接近实时 |
| medium | 769M | 约 1.1× | 快 |
| large-v3 | 1550M | 约 2.5× | 快 10–30 倍 |

**长音频自动降级（可选，默认关闭）**：打开后超过 30 分钟且没有显式指定模型时，
自动从 `large-v3` 换成 `medium`（日志会写 `Long recording ... switching model`）。
默认 `enabled: false`，也就是无论多长都使用配置的模型：

```yaml
transcribe:
  long_media:
    enabled: true
    threshold_minutes: 30
    model: "medium"
```

关闭时行为就是"永远用配置的模型"；命令里显式 `--model` 永远优先于这套策略。

## GPU 加速（NVIDIA，RTX 系列和 GTX 10xx / Quadro P 系列老卡）

```yaml
transcribe:
  device: "auto"        # auto = 先试 cuda，失败自动回退 cpu
  compute_type: "auto"  # cuda 按显卡能力选：RTX 等新卡 float16，Pascal 老卡 int8；cpu 用 int8
```

1. 装最新显卡驱动（要支持 CUDA 12）
2. 装 **CUDA 12.x 的 cuBLAS + cuDNN 9**（CTranslate2 4.7 的要求）。用源码运行时最省事：
   `pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"`，程序会自动找到这些库；
   便携版 exe 不带 CUDA 库：可以装 CUDA Toolkit + cuDNN，也可以用 PATH 上的 Python 执行上面的 pip 命令，exe 会自动找到
3. 保持 `device: auto`，启动日志会显示实际用的设备：

```text
Loading whisper model large-v3 (device=cuda compute=int8 threads=8 allocator=cuda_malloc_async)
```

显存参考：`large-v3` float16 约 3–4 GB；8 GB 以上可以放心用。
4 GB 的老卡（如 Quadro P1000）用 int8 也能跑 `large-v3` + beam 5：程序默认启用 CUDA 的
async 显存分配器（`CT2_CUDA_ALLOCATOR=cuda_malloc_async`，自己设置的值优先），
实测输出和速度都不变，但显存更省。

P1000 实测（4 分钟课程，beam 5）：英文用 `large-v3-turbo` 约 6× 实时、质量与 large-v3 相当；
中文 turbo 的同音错字明显更多，建议 `large-v3`（GPU 约 1.2× 实时，CPU 约 0.35×）。
详见 [doc/OPERATIONS.md](doc/OPERATIONS.md) 的 4l 节。

> 没有可用的 GPU 也没关系：程序会打印警告并自动回退到 `cpu/int8`；
> 转录中途显存不足时，也会自动用 CPU 重做这个文件。

## 支持的模型

`transcribe.model` 可以填任意 **CTranslate2** 模型名：

| 值 | 说明 |
|----|------|
| `large-v3` | 官方最大、最准（默认） |
| `large-v3-turbo` | 809M 参数，更快，精度略低 |
| `distil-large-v3` | 蒸馏版，约 6 倍速，偏英文 |
| `Systran/faster-whisper-*` | HuggingFace 上的模型 id，直接填 |
| 社区微调 | 中文 / 领域微调的 CTranslate2 模型同样可用 |

> Whisper 官方没有比 large-v3 更大的模型；更准一般靠**微调版**或更好的音频质量。

## 在线视频（可选）

默认开启。解析用 yt-dlp，**优先使用平台自带字幕**，没有字幕才下载音频转写。

- **B站**：CC 字幕（含 AI 字幕）需要登录 cookie。用浏览器扩展导出 Netscape 格式的
  `cookies.txt`，放到 `cookies/` 下，然后在 `config.yaml` 里填路径：

  ```yaml
  fetch:
    cookies_file: "cookies/bilibili.txt"
  ```

  程序会检查字幕**覆盖率**（低于 60% 视为不可用，自动转写），并校验字幕时长是否与
  视频匹配，避免拿到别的视频的字幕。
- **YouTube**：通常不需要登录；连不上就在 `fetch.proxy` 里填代理。建议装 Node.js 22+ 或 Deno。
  下载视频报 HTTP Error 403 时先更新 yt-dlp：`python -m pip install -U "yt-dlp[default]"`
- **抖音 / 快手**：实验性，通常需要 cookie。抖音弹窗地址（`...?modal_id=数字`）可以直接粘贴。
- 插入截图需要下载视频；下载失败时会跳过截图，照常出笔记。
- 不想要网络功能：`fetch.enabled: false`，页面和 `--fetch` 命令都会消失。

## 目录结构

```text
config.yaml        配置（相对路径可移植）
.env               API Key（不要提交）
videos/            放字幕 / 视频 / 录音（监听目录）
output/            生成的笔记（含 images/ 截图）
logs/              日志
cookies/           B站 cookie（可选，已在 .gitignore）
models/            说话人聚类 ONNX 模型（按需下载）
src/srt_daemon/    源码
doc/prompts/       三套提示词模板，可以直接改
doc/architecture.md  全部流程图（监听 / 笔记 / 转录 / 抓取 / 截图）
doc/GUI.md         界面说明
doc/OPERATIONS.md  部署、GPU、运维
```

说话人聚类模型需要放到 `models/speaker-diarization/`，见 `doc/OPERATIONS.md` 4f；
不装也能用，设 `transcribe.diarization.backend: none` 即可。

## 命令行

```powershell
python -m src.srt_daemon.app                       # 打开界面
python -m src.srt_daemon.main --scan               # 处理 videos/ 里所有新文件
python -m src.srt_daemon.main --once "x.vtt" --profile meeting
python -m src.srt_daemon.transcribe "videos/lecture.mp4" --model medium
python -m src.srt_daemon.transcribe --list         # 还有哪些没转录

# 转录 + 出笔记一步完成（指定说话人数与类型）
python -m src.srt_daemon.main --transcribe "会议.mp3" --num-speakers 3 --notes --profile meeting

python -m src.srt_daemon.fetch "https://b23.tv/xxx" --screenshots
python -m src.srt_daemon.fetch --dry-run "https://youtu.be/xxx"
```

> `transcribe` 只生产字幕；`main --transcribe ... --notes` 会在转录完成后
> 直接调用笔记流水线（GUI 里就是「转录后自动生成笔记」那个勾选）。

## 打包成 EXE

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File build_exe.ps1
# 产物：dist/SRTDaemon/SRTDaemon.exe（单文件夹便携版）
dist\SRTDaemon\SRTDaemon.exe --selftest
```

打包前请先关掉正在运行的 `SRTDaemon.exe`，否则会因文件占用失败。

## 常见问题

**杀毒软件报毒**：PyInstaller 打包的 exe 未签名，容易被误报，加白名单即可。

**笔记不生成**：看日志页 —— 常见是 API Key 没填、ffmpeg 不在 PATH、字幕没有可解析内容。

**笔记生成了但正文是空的（v0.3.0 的问题）**：v0.4.0 起，模型返回空内容会被当成失败并
自动重试，重试仍失败则报错，不会再写出一个只有文件头的空笔记。

**把视频丢进监听目录没反应**：这是默认行为（`auto_transcribe_media: false`）。
录音/视频请走「新建任务」页，那里能设说话人数和类型。

**选项目文件夹里的字幕能截图吗**：能。同目录同名视频（含 `talk.en.vtt` 这类语言后缀）
会自动被用作截图来源。

**转录太慢**：换 `medium`/`small`，或开 GPU；也可以打开长音频自动降级。

**GPU 加载失败**：确认 CUDA 12 cuBLAS + cuDNN 9 已装、驱动够新；不改也能自动回退 CPU。日志若显示 `device=cpu`，往上找 `Cannot load ... on cuda` 那行看原因。

**B站没有字幕**：确认 cookies 有效；有的分P 字幕只覆盖很小一部分，程序会拒绝这种字幕。

**说话人分错**：字幕没有音频时只能"推测说话人"；想要真实区分，请把音视频交给转录并
填「说话人数」。

## 更新日志

**v0.7.2（2026-12-22）**

- **修复便携版在有 NVIDIA 显卡、但没装 CUDA 运行库的电脑上转录直接失败**（v0.7.0、v0.7.1 受影响）：
  现在会打印警告并自动用 CPU 转录
- 便携版会自动使用 PATH 上的 Python 里用 pip 装的 cuBLAS / cuDNN，不必装完整的 CUDA Toolkit
- 「新建任务」的模型下拉菜单标出中文、英文的推荐模型，表单上方写明配套设置

**v0.7.1（2026-12-22）**

- **修复 YouTube 下载报 HTTP Error 403**：yt-dlp 更新到 2026.12.12，并支持用 Node.js 解 YouTube 的
  JavaScript 挑战
- **截图用的视频下载失败时，不再整篇笔记失败**：跳过截图，照常用字幕（或下载音频转写）出笔记
- 抖音网页弹窗地址（`...?modal_id=数字`）能识别了；抖音本身仍需要新鲜的 cookies
- **统一图标**：exe、窗口标题栏和托盘用同一个图标

**v0.7.0（2026-12-12）**

- **老 NVIDIA 显卡也能用 GPU 转录**：`compute_type: auto` 按显卡实际支持的精度选择，
  Pascal 卡（GTX 10xx、Quadro P1000 等）用 int8；以前固定 float16，在这些卡上加载失败后
  悄悄回退 CPU
- 用 pip 装的 cuBLAS / cuDNN（`nvidia-cublas-cu12`、`nvidia-cudnn-cu12`）会被自动找到
- 默认启用 CUDA async 显存分配器：4 GB 显存可跑 large-v3 + beam 5，输出和速度不变
- 转录中途 GPU 显存不足时，自动用 CPU 重做这个文件，不再整个任务失败
- 文档补充 P1000 实测：英文 / 中文课程，large-v3 与 large-v3-turbo、不同 beam 的速度和质量

**v0.6.4（2026-11-28）**

- 「添加文件夹…」选好后**不再自动开始**：只是选定，点「生成笔记」才开始批量处理

**v0.6.3（2026-11-28）**

- 「新建任务 → 本地字幕 → 笔记」新增**添加文件夹**：递归批量处理文件夹里的所有
  .srt/.vtt，失败不中断（命令行等价：`--once <文件夹> --profile course`）
- 自行选择视频/音频转录时，**字幕与笔记写回媒体所在文件夹**，不再进监听目录；
  因此只有勾选「转录后自动生成笔记」才会生成，不会被监听顺带处理
  （`transcribe.output_beside_source: true`）

**v0.6.2（2026-11-25）**

- **长笔记不再被截断**：输出预算 8192 → 32768；2 小时讲座（3627 条字幕）单次调用写完
- 分块阈值 1500 → 4000：普通讲座不再分块，笔记结构更连贯
- 若仍撞上限且已有部分内容，**自动从断点续写**（最多 2 次），不会再出现半句 / 半张表
- 进度文件带进程号：一次性的 `--scan` 不会误清正在进行中的转录进度

**v0.6.1（2026-11-23）**

- 截图提示词加了密度参照（约每 2–3 分钟一个），并明确"少于下限视为不合格"；
  32 分钟的讲座实测从 5 张提升到 11 张
- 若仍不足，自动追加一次"只补标记"的修订（`screenshots.retry_if_short`，默认开）
- 修掉日志页每行显示两次的问题（子进程 stdout 与日志文件尾部重复追加）

**v0.6.0（2026-11-23）**

- **截图数量按视频时长决定**：默认每分钟 0.5 张（20 分钟 → 10 张，90 分钟 → 45 张后截断），
  最少 3 张、上限 40 张；模型仍自己挑选值得看的时刻
- ffprobe 读取视频时长；范围写进提示词（如 20 分钟 → 要求 6–10 个标记），抽帧也按目标截断
- 设置页新增「按视频时长决定张数」与「每分钟张数」

**v0.5.2（2026-11-16）**

- 字幕 → 笔记的进度也统一了：读取字幕 → AI 总结（第 n/m 块）→ 插入截图（k/N）→ 写入笔记
- 单次 AI 调用没有中间进度时，显示 `已等待 00:16`，不再像卡死

**v0.5.1（2026-11-16）**

- **进度条修正**：v0.5.0 用的是 Tk 的不定长动画（每 ~20ms 扫一次），看起来像"永远走不到一半"；
  现在全部改为确定值，并按阶段分配区间，只会前进不会重置
- 任务页四行任务也显示真实进度
- 新增 `python -m src.srt_daemon.progress [--watch 2]`：不开界面也能看到当前阶段与百分比
  （便携包内另附 `查看任务进度.bat`）

**v0.5.0（2026-11-16）**

- **真实进度条**：转录显示 "已识别 25:00 / 总 1:03:43（39%）· 还剩约 49 分钟"，
  笔记生成按阶段推进（读取字幕 → AI 总结 n/m → 插入截图 k/N → 写入笔记）
- 进度写在 `output/.progress-*.json`，窗口关掉再打开还能接着看
- 打包版转录崩溃修复（Silero VAD 模型进包 + 缺失时自动关 VAD）
- 意外错误改为简短提示 + 完整堆栈写日志

**v0.4.1（2026-11-15）**

- 修复**打包版一转录就崩溃**：PyInstaller 没有收集 faster-whisper 的
  `silero_vad_v6.onnx`，一开 VAD 就报 `ONNXRuntimeError NO_SUCHFILE`。
  现在模型已进包；万一缺失也会自动关掉 VAD 继续跑
- 单个录音出错不再中断整批；窗口版出现意外错误时弹简短提示并把堆栈写进日志
- v0.4.0 的便携包**转录功能不可用**，请用 v0.4.1

**v0.4.0（2026-11-13）**

- 笔记可以在源文件夹里（`output.mode: source`），也可以继续集中存放
- 录音/视频默认走手动流程；`--notes` / `--profile` 让「转录 → 笔记」一条命令完成
- 截图：保持原片分辨率、标记后 6 秒内自动挑最佳帧、重新生成自动清理旧图
- 监听路径与手动路径统一到同一套流水线（修掉"监听不截图"的 bug）
- 空响应自动重试（修掉"生成空笔记"）；界面新增任务进度条与状态
- 字幕卡片可选笔记类型；修复选择项目文件夹外字幕时路径丢失
- 长音频自动降级改为可选（默认关闭）

**v0.3.0**：首个可分享版本（GUI + 便携版 EXE + 短视频/长音频/在线视频）

## 许可

MIT，见 [LICENSE](LICENSE)。欢迎提 issue / PR。
