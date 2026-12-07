MHeatmap — Funscript Heatmap Generator
=======================================

Double-click MHeatmap.exe. No installer, no Python needed.

HOW TO USE
1. Drop .funscript files (or a folder) onto the window, or use "Add files" /
   "Add folder". Dropping one file also loads the other axes of the same script.
2. Scripts list: one row per script group with the axes it contains. Click a row
   to preview that script.
3. Axes (L0…R2, vib, pump): toggle the rows you want; "All" / "L0 only" are
   shortcuts. Unavailable axes are greyed out.
4. Visual style: Gradient curve / Mirrored wave / Classic hybrid.
   Palette: Classic / Sunset / Cyber Neon / funlib (absolute speed).
5. Export: width (default 1920, presets 1080 / 1380 / 1920 / 2560) and the
   background opacity (0% = transparent PNG, 100% = solid; presets 0/50/100).
   File names get _bg<value> (e.g. _Axes_bg50.png) when it is not 100.
6. Changing axes, style, palette or opacity redraws automatically after a moment.
7. Canvas toolbar (top right of the preview): Dark / Light / Checker background,
   the current zoom, "Fit" and zoom in/out. Wheel zooms, drag pans,
   double-click fits.
8. Buttons:
   - Preview           — draw the image, nothing is written.
   - Generate & save   — write the PNG(s).
   - Copy image        — put the preview on the clipboard (Ctrl+C), paste it
                         into Paint, Word, a browser or a chat window.
   - Merge .funscript  — only export one multi-axis funscript per group
                         (funscript 2.0: actions = stroke axis, channels = the
                         other axes). No PNG is generated for this.
9. Output goes to <script folder>\heatmaps by default; "Change" picks another
   folder, "Auto" goes back to the default.
10. Language: English / 中文 buttons in the top bar. First launch asks once and
    remembers your choice (%APPDATA%\MHeatmap\settings.json).

KEYS
F5 preview · Ctrl+S generate & save · Ctrl+O add files · Ctrl+C copy · Ctrl+M merge

WINDOWS TIP
If Windows shows "Windows protected your PC", click "More info" -> "Run anyway".
That is the normal prompt for a small app without a code-signing certificate.

---
MHeatmap 使用说明

双击 MHeatmap.exe 即可运行，不用安装，也不用装 Python。

用法
1. 把 .funscript 文件（或文件夹）拖进窗口，或点「添加文件 / 添加文件夹」。
   拖单个文件会自动带上同组的其他轴。
2. 「脚本」列表：每个脚本组一行，后面标着它包含哪些轴。点一行就预览那个脚本。
3. 「轴」（L0…R2、vib、pump）：点亮要画的行；「全选」「仅 L0」是快捷操作，
   没有的轴会变灰不可点。
4. 视觉方案：融合山峰曲线 / 镜像波形 / 经典升级。
   配色：经典 / 暖焰 / 霓虹青紫 / funlib（绝对速度）。
5. 「输出参数」：宽度（默认 1920，预设 1080 / 1380 / 1920 / 2560）与背景透明度
   （0% 全透明、100% 不透明，预设 0/50/100）。非 100% 时文件名会带
   _bg<数值>（例如 _Axes_bg50.png）。
6. 切轴、切风格、切配色、拖透明度时会自动重画（稍等一下）。
7. 画布右上角的工具条：深色 / 浅色 / 棋盘 背景、当前缩放、「适应」、放大缩小。
   滞轮缩放，拖动平移，双击适应窗口。
8. 按钮：
   - 预览          — 只画图，不写文件。
   - 生成并保存    — 写出 PNG。
   - 复制图片      — 把预览放进剪贴板（Ctrl+C），可直接粘到画图、Word、
                      浏览器或聊天窗口。
   - 合并脚本      — 只导出单文件多轴 funscript（2.0 格式：actions 是行程轴，
                     channels 是其余轴），不会生成图片。
9. 默认输出到 <脚本目录>\heatmaps；「更改」可以换目录，「自动」恢复默认。
10. 语言：右上角 English / 中文 随时切换；第一次打开会问一次并记住选择
    （存于 %APPDATA%\MHeatmap\settings.json）。

快捷键
F5 预览 · Ctrl+S 生成 · Ctrl+O 加文件 · Ctrl+C 复制 · Ctrl+M 合并

提示
若出现「Windows 已保护你的电脑」，点「更多信息」→「仍要运行」即可
（没有数字签名的小程序都会这样提示）。
