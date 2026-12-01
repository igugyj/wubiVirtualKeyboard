# 五笔 86 字根键盘悬浮窗

一个基于 PySide6 的桌面悬浮键盘：按下按键时高亮对应键位，并显示该键的字根、键名字根、一级简码和分区信息。字根数据来自 `assets/roots-table.tsv`（使用私用区 PUA 码位编码），字形由 `assets/WubiUnits.ttf` 渲染。

![screenshots](screenshots/image.png)

## 运行

环境要求：Python 3.13，使用 [uv](https://docs.astral.sh/uv/) 管理。

依赖（`pyside6`、`pynput`）已声明在 `pyproject.toml` 并在 `uv.lock` 中锁定：

```powershell
uv sync
uv run main.py
```

## 操作

- 窗口无边框、鼠标穿透、始终置顶，因此不能用鼠标拖动或点击。
- `Alt+F` 显示 / 隐藏键盘（托盘菜单也可切换）。
- 退出：右键托盘图标 → “退出”。

## 可调参数

参数集中在 `main.py` 顶部「用户可调参数」区：

| 常量                 | 作用                                              | 默认值    |
| -------------------- | ------------------------------------------------- | --------- |
| `KEYBOARD_SCALE`     | 整体缩放比例，`1.0` 为默认大小                    | `0.6`     |
| `BACKGROUND_OPACITY` | 背景透明度，`0.0` 全透明，`1.0` 不透明            | `0.40`    |
| `FONT_OPACITY`       | 文字透明度，单独设置                              | `1.0`     |
| `TOGGLE_HOTKEY`      | 显示/隐藏快捷键，pynput 语法，如 `<ctrl>+<alt>+k` | `<alt>+f` |

修改快捷键后，托盘提示、菜单项和窗口内提示会同步更新；无效的热键语法会在启动时报错。

## 修改字根数据

编辑 `assets/roots-table.tsv`：每行形如 `G〈11〉`，列为 分区 / 笔画 / 键名字根 / 基本字根 / 扩充字根 / 识别码，其中只有「键名字根」和「基本字根」会被绘制。单元格用反引号包裹字形，`<br>` 表示换行。`Z` 键为万能键，由代码自动注入。

字形是 PUA 码位，必须依赖 `WubiUnits.ttf` 才能显示；新增字根需要有对应字形覆盖，否则显示为缺字。缺少字体会弹出错误提示并退出。

## 说明

- 程序通过临时目录下的锁文件（内容为 PID）保证单实例；重复启动会提示“程序已经在运行”并退出。进程崩溃留下的过期锁文件会被自动清理，不占用任何端口。
- 项目没有测试、linter 或 CI 配置，改动请通过实际启动窗口验证。

## 致谢

- [五笔拆解查询 search-wubi](https://hantang.github.io/search-wubi/) / [GitHub 仓库](https://github.com/hantang/search-wubi)：字根拆解数据与 `assets/WubiUnits.ttf` 字形参考了该项目（其字根数据与字体源自 86wb.ysepan.com）。
- [双拼练习辅助工具](https://pg25-lsae.eu.org/posts/python-zrm-float-tool/)（Pfolg / igugyj's blog）：本项目的 PySide6 悬浮窗、pynput 按键监听线程、托盘菜单与单实例设计源自该文思路；原版用于自然码双拼练习，本项目改造为五笔 86 字根提示。
