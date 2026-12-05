"""MHeatmap 功能检查：解析 / 渲染 / 透明度 / 轴选择 / 合并 / 剪贴板 / 双语界面。

用法：py -3 tools/run_checks.py
"""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mheatmap import core  # noqa: E402
from mheatmap.i18n import STRINGS, text  # noqa: E402

FAILS: list[str] = []
SAMPLES = Path(r"D:\AI自写软件\heatmapgen-ui\refs\reference_like")
SIMPLE = Path(r"D:\AI自写软件\heatmapgen-ui\samples")


def check(name: str, condition, detail: str = "") -> None:
    print(("  ok   " if condition else "  FAIL ") + name + (f"  [{detail}]" if detail else ""))
    if not condition:
        FAILS.append(name)


def curve_pixels(image, style: str = "classic_hybrid") -> list[tuple[int, int, int]]:
    """透明底下按 alpha 找出曲线像素，避免把黑底当成黑线。"""
    pixels = image.load()
    row = core.row_height(style)
    top = core.TOP_MARGIN + row - 36
    return [pixels[x, y][:3]
            for y in range(top, min(top + 34, image.size[1]))
            for x in range(core.AXIS_COLUMN + 2, image.size[0] - 6)
            if pixels[x, y][3] > 40]


def settings_path() -> Path:
    return Path(os.environ.get("APPDATA") or Path.home()) / "MHeatmap" / "settings.json"


def write_settings(**values) -> None:
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")


def clipboard_formats() -> dict:
    user32 = ctypes.windll.user32
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
    user32.RegisterClipboardFormatW.restype = wintypes.UINT
    user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    result = {"open": False, "dib": False, "png": False}
    if not user32.OpenClipboard(None):
        return result
    result["open"] = True
    try:
        result["dib"] = bool(user32.IsClipboardFormatAvailable(8))
        png_format = user32.RegisterClipboardFormatW("PNG")
        result["png"] = bool(user32.IsClipboardFormatAvailable(png_format)) if png_format else False
    finally:
        user32.CloseClipboard()
    return result


def test_core():
    print("\n[1] 解析与分组")
    actions, duration = core.read_funscript(next(SAMPLES.glob("*.funscript")))
    check("读取 funscript", len(actions) > 100 and duration > 0, f"{len(actions)} actions, {duration:.0f} ms")
    check("轴后缀识别 surge", core.split_axis(Path("a.surge.funscript")) == ("L1", "a"))
    check("轴后缀识别 .l0", core.split_axis(Path("b.L0.funscript")) == ("L0", "b"))
    check("无后缀按主轴处理", core.split_axis(Path("c.funscript")) == ("L0", "c"))
    check("行标签带 ::token", core.row_label(Path("a.roll.funscript")) == "a.roll.funscript::roll")
    files = core.collect_inputs([SAMPLES])
    groups = core.group_files(files)
    check("一组 6 轴", len(groups) == 1 and len(groups[0]["axes"]) == 6, f"{len(groups)} group(s)")
    single = core.collect_inputs([next(SAMPLES.glob("*.funscript"))])
    check("拖单个文件带出同组", len(single) == 6, str(len(single)))
    check("同一文件不会重复", len(core.collect_inputs([SAMPLES, SAMPLES])) == len(files))
    check("通道名与 funlib 一致",
          [core.CHANNEL_NAMES[axis] for axis in ("L0", "L1", "L2", "R0", "R1", "R2")]
          == ["stroke", "surge", "sway", "twist", "roll", "pitch"],
          str(sorted(core.CHANNEL_NAMES.items())))


def test_render(work: Path):
    print("\n[2] 渲染 / 背景透明度 / 轴筛选")
    files = core.collect_inputs([SAMPLES])
    axes = core.group_files(files)[0]["axes"]

    style = core.styles.DEFAULT_STYLE
    tall = core.TOP_MARGIN + core.row_height(style) * 6
    classic = core.TOP_MARGIN + core.row_height("classic_hybrid") * 6

    check("默认宽度 1920", core.DEFAULT_WIDTH == 1920
          and core.render_group(axes, bg_opacity=100).width == 1920,
          str(core.DEFAULT_WIDTH))
    image = core.render_group(axes, 1380, bg_opacity=100)
    check("默认尺寸按风格行高", image.size == (1380, tall), str(image.size))
    check("不透明版 alpha 全 255", image.getchannel("A").getextrema() == (255, 255),
          str(image.getchannel("A").getextrema()))
    check("经典风格行高更矮",
          core.render_group(axes, 1380, style="classic_hybrid").size == (1380, classic))
    check("镜像波形能渲染",
          core.render_group(axes, 1380, style="mirrored_wave").size == (1380, tall))

    transparent = core.render_group(axes, 1380, bg_opacity=0)
    alpha = transparent.getchannel("A").getextrema()
    check("透明度 0 = 全透明底", alpha[0] == 0 and alpha[1] == 255, str(alpha))
    check("透明版角落 alpha=0", transparent.getpixel((0, 0))[3] == 0)
    check("透明版轴块不透明", transparent.getpixel((10, 60))[3] == 255)
    plot_w = 1380 - core.AXIS_COLUMN - core.RIGHT_PAD
    stats_w = min(core.STATS_WIDTH, max(220, plot_w // 3))
    capsule_x = core.AXIS_COLUMN + plot_w - stats_w - 11 + 6
    capsule_alpha = transparent.getpixel((capsule_x, core.TOP_MARGIN + 20))[3]
    check("透明底统计有胶囊底托", capsule_alpha >= 140, str(capsule_alpha))

    half = core.render_group(axes, 1380, bg_opacity=50)
    check("透明度 50 = alpha≈127", half.getpixel((0, 0))[3] == 127, str(half.getpixel((0, 0))))

    subset = core.render_group(axes, 1380, enabled={"L0", "R2"})
    check("只画选中的 2 个轴",
          subset.size == (1380, core.TOP_MARGIN + core.row_height(style) * 2), str(subset.size))
    none_error = False
    try:
        core.render_group(axes, 1380, enabled=set())
    except ValueError:
        none_error = True
    check("一个轴都不选时报错", none_error)

    # 曲线配色回归防线：funlib 色阶下按住不动的段必须是青色，绝不能黑
    hold_actions = [{"at": 0, "pos": 50}, {"at": 6000, "pos": 50},
                    {"at": 6400, "pos": 10}, {"at": 12000, "pos": 10}]
    hold_path = work / "hold.funscript"
    hold_path.write_text(json.dumps({"version": "1.0", "actions": hold_actions},
                                    ensure_ascii=False), encoding="utf-8")
    hold_image = core.render_group({"L0": hold_path}, 900, bg_opacity=0,
                                   style="classic_hybrid", palette="funlib")
    colours = curve_pixels(hold_image)
    black = [colour for colour in colours if sum(colour) < 60]
    cyan = [colour for colour in colours if colour[1] > 120 and colour[2] > 120 and colour[0] < 90]
    check("静止段曲线画得出来", len(colours) > 100, str(len(colours)))
    check("静止段曲线不是黑色", len(black) * 50 <= len(colours),
          f"black={len(black)}/{len(colours)}")
    check("静止段曲线是青色系", len(cyan) * 2 > len(colours),
          f"cyan={len(cyan)}/{len(colours)}")
    check("速度色阶与 funlib 一致",
          core.speed_to_rgb(0) == (0, 238, 255)
          and core.speed_to_rgb(250) == (232, 189, 0)
          and core.speed_to_rgb(591) == (168, 0, 198)
          and core.speed_to_rgb(900) == (0, 87, 88),
          f"{core.speed_to_rgb(0)} {core.speed_to_rgb(250)} {core.speed_to_rgb(591)}")

    # 热力带 = funlib 的 toSvgBackgroundGradient：只取折返点、长段按 ~1s 切开、
    # 短段合并到 >=1s、首尾补 0 速锚点。golden 是 funlib 在同一份脚本上的输出。
    gradient = [(0, 5), (400, 95), (1200, 10), (3400, 60), (4600, 0),
                (5000, 100), (9000, 50), (11000, 5)]
    stops = core.gradient_stops(gradient, 12000)
    golden = [(0.0, 225.0), (200.0, 225.0), (800.0, 106.25), (2300.0, 22.7273),
              (4000.0, 50.0), (4800.0, 250.0), (5600.0, 15.8333), (11000.0, 15.8333),
              (11100.0, 0.0)]
    check("热力渐变 stops 与 funlib 一致",
          len(stops) == len(golden)
          and all(abs(at - ref_at) < 0.01 and abs(speed - ref_speed) < 0.001
                  for (at, speed), (ref_at, ref_speed) in zip(stops, golden)),
          str([(round(at), round(speed, 2)) for at, speed in stops]))

    band = core.Image.new("RGBA", (600, core.THIN_BAND_HEIGHT), (0, 0, 0, 0))
    core.draw_thin_band(band, gradient, 12000, 0, 0, 600, palette="funlib")
    check("色带列按 stops 线性插值", band.getpixel((20, 4))[:3] == (121, 224, 43),
          str(band.getpixel((20, 4))))
    check("色带列不透明", band.getpixel((300, 4))[3] == core.BAND_ALPHA,
          str(band.getpixel((300, 4))))
    check("超出末端的列不画色带", band.getpixel((590, 4))[3] == 0,
          str(band.getpixel((590, 4))))
    check("配色可切换",
          core.styles.ramp_colour("classic", 0.5) != core.styles.ramp_colour("cyber", 0.5)
          and core.styles.ramp_colour("sunset", 0.5) != core.styles.ramp_colour("classic", 0.5),
          f"{core.styles.ramp_colour('classic', 0.5)} {core.styles.ramp_colour('cyber', 0.5)}")

    # 曲线颜色按 funlib 的 500ms 同向合并
    same_way = [(0, 50), (100, 60), (200, 70), (300, 80)]
    merged_speeds = [speed for _start, _end, speed in core.speed_lines(same_way)]
    check("同向短段合并成一个速度", len(merged_speeds) == 3
          and len({round(speed, 6) for speed in merged_speeds}) == 1,
          str([round(speed, 2) for speed in merged_speeds]))
    long_run = [(0, 50), (200, 60), (400, 70), (900, 80)]
    long_speeds = [speed for _start, _end, speed in core.speed_lines(long_run)]
    check("超过 500ms 的同向段不合并", len({round(speed, 6) for speed in long_speeds}) > 1,
          str([round(speed, 2) for speed in long_speeds]))

    # 统计口径：Actions 是峰值数（funlib toStats），不是原始点数
    sample_actions, _ = core.read_funscript(axes["L0"])
    peaks, stat_max, stat_avg = core.funscript_stats(sample_actions)
    check("统计口径按 funlib（Actions 是峰值数）",
          stat_max > 0 and stat_avg > 0,
          f"peaks={peaks} max={stat_max} avg={stat_avg}")
    check("峰值数不超过原始点数", peaks <= len(sample_actions),
          f"{peaks}/{len(sample_actions)}")
    check("时长按秒四舍五入",
          core.format_duration(44348) == "0:44" and core.format_duration(236000) == "3:56",
          f"{core.format_duration(44348)} {core.format_duration(236000)}")

    single = core.render_group({"L0": axes["L0"]}, 1380)
    row_h = core.row_height(core.styles.DEFAULT_STYLE)
    check("单轴只画一行", single.size == (1380, core.TOP_MARGIN + row_h), str(single.size))
    check("宽度可调", core.render_group(axes, 3000).size
          == (3000, core.TOP_MARGIN + row_h * 6))
    check("宽度下限 640", core.render_group(axes, 100).size
          == (640, core.TOP_MARGIN + row_h * 6))


def test_merge(work: Path):
    print("\n[3] 合并多轴")
    files = core.collect_inputs([SAMPLES])
    axes = core.group_files(files)[0]["axes"]

    data = core.merge_axes(axes, enabled={"L0", "R0", "R1", "R2"}, title="demo")
    check("version 2.0", data["version"] == "2.0", data["version"])
    check("主轴用 L0 的 actions", len(data["actions"]) == len(core.read_funscript(axes["L0"])[0]))
    check("附加轴走 channels 对象", list(data["channels"]) == ["twist", "roll", "pitch"],
          str(list(data["channels"])))
    check("附加轴带 actions", all(entry["actions"] for entry in data["channels"].values()))

    def action_ok(items):
        return all(isinstance(item, dict) and set(item) == {"at", "pos"}
                   and isinstance(item["at"], int) and isinstance(item["pos"], int)
                   for item in items)

    check("主轴 actions 是 at/pos 对象", action_ok(data["actions"]), str(data["actions"][:1]))
    check("附加轴 actions 是 at/pos 对象",
          all(action_ok(entry["actions"]) for entry in data["channels"].values()))
    main_times = [item["at"] for item in data["actions"]]
    check("时间单调不回退", all(a <= b for a, b in zip(main_times, main_times[1:])))
    check("位置在 0-100", all(0 <= item["pos"] <= 100 for item in data["actions"]))
    check("metadata.duration 用秒", abs(data["metadata"]["duration"] - 880.0) < 1.0,
          str(data["metadata"]["duration"]))
    check("metadata.durationTime 是 HH:MM:SS.mmm",
          data["metadata"]["durationTime"] == "00:14:40.000", data["metadata"]["durationTime"])

    path = core.write_funscript(work / "demo_merged.funscript", data)
    loaded = json.loads(path.read_text(encoding="utf-8"))
    check("落盘后可解析", loaded["version"] == "2.0"
          and bool(loaded["channels"]["twist"]["actions"]))
    check("落盘后仍是 at/pos 对象", set(loaded["actions"][0]) == {"at", "pos"},
          str(loaded["actions"][0]))

    # vib / pump 没有 funlib 通道名，但合并时也不能被丢掉
    vib_dir = work / "vib"
    vib_dir.mkdir()
    for name, pairs in (("vio.funscript", ((0, 10), (500, 90))),
                        ("vio.vib.funscript", ((0, 5), (500, 95)))):
        (vib_dir / name).write_text(json.dumps({
            "version": "1.0", "metadata": {"title": "vio"},
            "actions": [{"at": at, "pos": pos} for at, pos in pairs]}), encoding="utf-8")
    vib_axes = core.group_files(core.collect_inputs([vib_dir]))[0]["axes"]
    vib_merged = core.merge_axes(vib_axes, enabled=set(vib_axes))
    check("vib 轴不会被合并丢掉", list(vib_merged.get("channels", {})) == ["vib"],
          str(list(vib_merged.get("channels", {}))))

    only = core.merge_axes(axes, enabled={"R1"})
    check("只选一个轴时没有 channels 键", "channels" not in only and only["version"] == "2.0")


def test_i18n():
    print("\n[4] 双语词条")
    missing = [key for key, value in STRINGS.items() if len(value) != 2 or not all(value)]
    check("每条都有中英文", not missing, str(missing[:4]))
    check("英文默认文案", text("en", "preview") == "Preview")
    check("中文文案", text("zh", "preview") == "预览")
    check("新增按钮文案", text("en", "copy") == "Copy image" and text("zh", "merge") == "合并脚本")


def test_ui(work: Path):
    print("\n[5] 界面流程")
    write_settings(language="en", width=1380, bg_opacity=100)
    import app as gui

    root = gui.TkinterDnD.Tk() if gui.HAS_DND else gui.tk.Tk()
    application = gui.App(root, [])
    root.update()

    check("默认英文界面", application.lang == "en")
    application.add_inputs([str(SAMPLES)])
    root.update()
    check("输入统计", "6 script(s)" in application.summary_var.get(), application.summary_var.get())
    check("轴按钮全部可用", all(application.axis_pills[name]._enabled
                              for name in ("L0", "L1", "L2", "R0", "R1", "R2")))
    check("缺失轴被禁用", not application.axis_pills["vib"]._enabled)

    def pump(timeout=120.0):
        end = time.time() + timeout
        while time.time() < end:
            root.update()
            if not application.busy:
                return True
            time.sleep(0.02)
        return False

    application._start("preview")
    check("预览任务结束", pump())
    tall = core.TOP_MARGIN + core.row_height(core.styles.DEFAULT_STYLE) * 6
    check("预览得到图片",
          application.image is not None and application.image.size == (1380, tall),
          str(application.image.size if application.image else None))

    # 只保留 L0 + R1
    for name in ("L1", "L2", "R0", "R2"):
        application._toggle_axis(name)
    root.update()
    application._start("preview")
    check("选轴后预览结束", pump())
    check("只画 2 行", application.image.size == (1380, core.TOP_MARGIN
          + core.row_height(core.styles.DEFAULT_STYLE) * 2), str(application.image.size))

    # 复制到剪贴板
    application.copy_image()
    root.update()
    formats = clipboard_formats()
    check("剪贴板拿到 CF_DIB", formats["open"] and formats["dib"], str(formats))
    check("剪贴板同时有 PNG", formats["png"], str(formats))

    # 背景 50% + 保存
    application.opacity_var.set(50)
    application._on_opacity(50)
    out_dir = work / "out"
    application.out_override = str(out_dir)
    application._start("save")
    check("保存任务结束", pump())
    png = sorted(out_dir.glob("*.png"))
    check("文件名带背景透明度", png and png[0].name.endswith("_Axes_bg50.png"),
          str([p.name for p in png]))

    # 单独合并：不生成图片
    application.image = None
    application._start("merge")
    check("合并任务结束", pump())
    merged = sorted(out_dir.glob("*.funscript"))
    png_after = sorted(out_dir.glob("*.png"))
    check("合并只写 funscript", len(merged) == 1 and len(png_after) == len(png),
          f"{len(merged)} funscript / {len(png_after)} png")
    if merged:
        data = json.loads(merged[0].read_text(encoding="utf-8"))
        check("合并脚本含选中轴", data["version"] == "2.0"
              and list(data["channels"]) == ["roll"], str(list(data.get("channels", {}))))
        check("合并脚本 actions 为对象",
              isinstance(data["actions"][0], dict) and set(data["actions"][0]) == {"at", "pos"},
              str(data["actions"][0]))
    check("合并后状态栏有提示", "Merged" in application.status_var.get(), application.status_var.get())

    application._switch_language("zh")
    root.update()
    check("切到中文", application.preview_button._label == "预览", application.preview_button._label)
    settings = json.loads((Path(os.environ["APPDATA"]) / "MHeatmap" / "settings.json")
                          .read_text(encoding="utf-8"))
    check("语言写入配置", settings.get("language") == "zh")
    check("轴选择写入配置", settings.get("axes") is not None, str(settings.get("axes")))
    application._switch_language("en")
    root.update()
    application.on_close()


def walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from walk(child)


def test_first_run():
    print("\n[6] 首次启动的语言选择")
    write_settings()
    import app as gui

    root = gui.TkinterDnD.Tk() if gui.HAS_DND else gui.tk.Tk()
    picked = {}

    def choose():
        for widget in walk(root):
            if isinstance(widget, gui.tk.Toplevel):
                for button in walk(widget):
                    if isinstance(button, gui.Pill) and button._label == "中文":
                        picked["found"] = True
                        button._command()
                        return

    root.after(500, choose)
    application = gui.App(root, [])
    root.update()
    check("首次启动弹出语言选择", bool(picked.get("found")))
    check("点中文后界面变中文", application.lang == "zh"
          and application.preview_button._label == "预览", application.preview_button._label)
    application.on_close()
    write_settings(language="en", width=1380)


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="mheatmap-test-"))
    print(f"临时目录：{work}")
    # 界面用例会改写真实的 settings.json，跑完必须还原
    saved = settings_path()
    backup = saved.read_bytes() if saved.exists() else None
    try:
        test_core()
        test_render(work)
        test_merge(work)
        test_i18n()
        test_ui(work)
        test_first_run()
    finally:
        if backup is not None:
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(backup)
        elif saved.exists():
            saved.unlink()
    shutil.rmtree(work, ignore_errors=True)
    print("\n结果：" + ("全部通过" if not FAILS else f"{len(FAILS)} 项失败 → {FAILS}"))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
