# 第三方组件与授权 / Third-party notices

俊然阅读器项目自行编写的源码以 GNU Affero General Public License v3.0 only（SPDX: AGPL-3.0-only）发布。第三方组件仍适用各自的授权及版权声明，独立上游许可不因本项目采用 AGPL 而被改变。

## 已发布的桌面发行版
以下组件清单对应 `desktop-1.3-1.2` 的 macOS 1.3 / Windows 1.2 两个原始 ZIP；不代表后续版本的依赖清单。

- PyMuPDF 1.26.7 与其 MuPDF 1.26.12：GNU AGPL v3 或 Artifex 商业授权。本项目按 AGPL 使用。见 [上游授权说明](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright)。
- PyMuPDF 对应源代码：[PyPI 1.26.7 源码包](https://pypi.org/project/PyMuPDF/1.26.7/#files)；MuPDF 对应源代码：[1.26.12 官方源码](https://mupdf.com/downloads/archive/mupdf-1.26.12-source.tar.gz)。两者的原始源码压缩包亦在 [本次发行页面](https://github.com/liyouting027-del/junran-reader/releases/tag/desktop-1.3-1.2) 提供。
- CPython：macOS 3.12.15、Windows 3.12.10（从发行包二进制版本字符串核对）；适用 PSF 及随附组件的许可证。上游源码：[3.12.15](https://www.python.org/downloads/release/python-31215/)、[3.12.10](https://www.python.org/downloads/release/python-31210/)。
- 发行包保留 Python 运行时及各 wheel 随附的许可证文件；原始文件的路径和元数据见发行页面附带的源码包。MuPDF 源码包包含其第三方子组件及相应许可声明。

### macOS-arm64-1.3

| 组件 | 版本 | 上游 |
| --- | --- | --- |
| certifi | 2026.11.20 | [PyPI](https://pypi.org/project/certifi/2026.11.20/) |
| charset-normalizer | 3.5.3 | [PyPI](https://pypi.org/project/charset-normalizer/3.5.3/) |
| numpy | 2.2.6 | [PyPI](https://pypi.org/project/numpy/2.2.6/) |
| pillow | 12.1.1 | [PyPI](https://pypi.org/project/pillow/12.1.1/) |
| PyMuPDF | 1.26.7 | [PyPI](https://pypi.org/project/PyMuPDF/1.26.7/) |
| reportlab | 4.4.10 | [PyPI](https://pypi.org/project/reportlab/4.4.10/) |

### Windows-x64-1.2

| 组件 | 版本 | 上游 |
| --- | --- | --- |
| certifi | 2026.11.20 | [PyPI](https://pypi.org/project/certifi/2026.11.20/) |
| charset-normalizer | 3.5.3 | [PyPI](https://pypi.org/project/charset-normalizer/3.5.3/) |
| numpy | 2.2.6 | [PyPI](https://pypi.org/project/numpy/2.2.6/) |
| pillow | 12.1.1 | [PyPI](https://pypi.org/project/pillow/12.1.1/) |
| PyMuPDF | 1.26.7 | [PyPI](https://pypi.org/project/PyMuPDF/1.26.7/) |
| reportlab | 4.4.10 | [PyPI](https://pypi.org/project/reportlab/4.4.10/) |
| typing_extensions | 4.16.0 | [PyPI](https://pypi.org/project/typing_extensions/4.16.0/) |
| winrt-runtime | 4.2.1 | [PyPI](https://pypi.org/project/winrt-runtime/4.2.1/) |
| winrt-Windows.Foundation | 4!10.0.28000.3231 | [PyPI](https://pypi.org/project/winrt-Windows.Foundation/4%2110.0.28000.3231/) |
| winrt-Windows.Foundation.Collections | 4!10.0.28000.3231 | [PyPI](https://pypi.org/project/winrt-Windows.Foundation.Collections/4%2110.0.28000.3231/) |
| winrt-Windows.Globalization | 4!10.0.28000.3231 | [PyPI](https://pypi.org/project/winrt-Windows.Globalization/4%2110.0.28000.3231/) |
| winrt-Windows.Graphics.Imaging | 4!10.0.28000.3231 | [PyPI](https://pypi.org/project/winrt-Windows.Graphics.Imaging/4%2110.0.28000.3231/) |
| winrt-Windows.Media.Ocr | 4!10.0.28000.3231 | [PyPI](https://pypi.org/project/winrt-Windows.Media.Ocr/4%2110.0.28000.3231/) |
| winrt-Windows.Storage.Streams | 4!10.0.28000.3231 | [PyPI](https://pypi.org/project/winrt-Windows.Storage.Streams/4%2110.0.28000.3231/) |

发行版许可证、对应源码、依赖声明和构建说明均可从 [Releases](https://github.com/liyouting027-del/junran-reader/releases/tag/desktop-1.3-1.2) 免费获取。
