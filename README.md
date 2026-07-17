# MUI Map Builder for macOS

原生 macOS 工具，用于：

- 在地图上选择全球任意区域；
- 精确计算 XYZ 瓦片数量并估算容量；
- 下载 7–16 级区域瓦片；
- 导入本地 XYZ 瓦片并仅补下载缺失文件；
- 自动合并 Meshtastic Device UI 官方全球 1–6 基础地图；
- 生成 MBR + FAT32 的 `.img` 文件，供 Balena Etcher 烧录。
- 在“设置…”中切换中文与 English。

## 构建

```bash
cd /Users/ycl/MUIMapBuilder
swift build -c release
```

项目附带的 `build-app.sh` 会生成可双击运行的 Universal `.app`
（Apple Silicon + Intel，最低 macOS 14）。

别人使用时，将 `dist/MUI Map Builder.app` 压缩为 ZIP 后发送即可。当前使用
本地临时签名，首次运行需要在 Finder 中右键应用并选择“打开”。若要消除该提示，
需要 Apple Developer ID 签名和公证。

## 地图源

XYZ 模板必须包含 `{z}`、`{x}`、`{y}`，例如：

```text
https://example.com/tiles/{z}/{x}/{y}.png
```

请使用 Geoapify、自建服务或明确允许离线下载的 XYZ 地图服务，并遵守其配额与署名要求。

本地瓦片支持以下目录层级：

```text
maps/style/z/x/y.png
style/z/x/y.png
z/x/y.png
```
