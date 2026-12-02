# 第三方许可声明 / Third-Party Notices

本项目自身代码使用 **MIT License**，见项目根目录 `LICENSE`。

打包产物（`dist/main`）中包含下列第三方组件。分发可执行文件时，请连同本文件、`LICENSE` 以及 `licenses/` 目录一起提供。

| 组件 | 版本 | 用途 | 许可证 | 许可证文本 |
| --- | --- | --- | --- | --- |
| PySide6 / Shiboken6（Qt for Python） | 6.12.1 | GUI、托盘、绘图 | LGPL-3.0-only（亦可选 GPL-2.0 / GPL-3.0） | `licenses/LGPL-3.0.txt`、`licenses/GPL-3.0.txt` |
| Qt 6 运行库与插件（随 PySide6 打包） | 6.12.1 | GUI 运行库 | LGPL-3.0-only（或 GPL-2.0 / GPL-3.0 / 商业许可） | `licenses/LGPL-3.0.txt`、`licenses/GPL-3.0.txt` |
| pynput | 1.8.2 | 全局按键监听 | LGPLv3 | `licenses/pynput-COPYING.LGPL`、`licenses/LGPL-3.0.txt`、`licenses/GPL-3.0.txt` |
| pywin32-ctypes | 0.2.3 | pynput 的 Windows 后端 | BSD-3-Clause | `licenses/pywin32-ctypes-LICENSE.txt` |
| PyInstaller | 6.22.3 | 打包工具；bootloader 嵌入 exe | GPLv2 或更新版本 + Bootloader Exception | `licenses/PyInstaller-COPYING.txt` |
| PyInstaller hooks-contrib | 2026.10 | 打包期 hooks（不进入运行时） | BSD 风格条款，见文件 | `licenses/PyInstaller-hooks-contrib-LICENSE.txt` |

## 说明

- **Qt / PySide6**：本项目按 LGPLv3 选项使用。程序通过 Qt 动态库链接；如需获得可重新链接的 Qt 对应源码，可从 Qt 官方下载源码并按官方文档构建：<https://download.qt.io/archive/qt/>、<https://doc.qt.io/qt-6/build-sources.html>。
- **pynput (LGPLv3)**：LGPLv3 文本引用 GPLv3，因此两者都随包提供。
- **PyInstaller**：其 **Bootloader Exception** 允许把 bootloader 与你的程序组合并以你选择的许可证分发（本项目为 MIT）；该例外条款及 GPLv2 全文见 `licenses/PyInstaller-COPYING.txt`。
- **字根数据与字形**：`assets/roots-table.tsv` 与 `assets/WubiUnits.ttf` 参考了 [hantang/search-wubi](https://github.com/hantang/search-wubi)，其字根数据与字形源自 86wb.ysepan.com。上游仓库未标注明确许可证，此处仅作署名与来源说明；如需商业分发请自行核实授权情况。
- 首次运行生成的 `config.json` 是用户配置，不属于第三方许可文件。
