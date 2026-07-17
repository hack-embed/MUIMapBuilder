# MUI 一键化烧录 / 用户手册

![MUI Map Builder](images/usage-01.png)

适用软件：MUI Map Builder  
适用平台：macOS / Windows  
适用场景：为 Meshtastic Device UI / MUI 设备制作可写入 SD 卡的离线地图瓦片镜像。

## 1. 背景

Meshtastic MUI 的地图本质上读取的是 SD 卡里的 XYZ 瓦片文件。官方流程并不是必须使用 `.img`，而是要求你把瓦片放到正确目录，例如：

```text
/maps/openstreetmap/1/0/0.png
/maps/openstreetmap/2/x/y.png
/maps/openstreetmap/...
```

实际使用时，普通用户容易卡在几个地方：

1. 官方文档跳转较多，流程不够直观。
2. 瓦片目录结构容易放错。
3. 官方基础地图只提供低缩放等级，想看街道还要自己准备更高等级瓦片。
4. SD 卡可能是 FAT16、FAT32、exFAT 或其它格式，格式不合适时设备可能读不到。
5. 即使文件复制进 SD 卡，只要路径、样式名、缩放等级不匹配，MUI 里也可能显示空白。

MUI Map Builder 的目标就是把这些步骤自动化：选择区域、下载或导入瓦片、打包成正确目录结构，并生成一个可以直接用 Balena Etcher 写入 SD 卡的 `.img` 镜像。

![Balena Etcher](images/usage-02.png)

## 2. 这个 App 做什么

MUI Map Builder 可以：

- 在地图上框选目标区域；
- 自动计算瓦片数量和估算容量；
- 自动加入 Meshtastic 官方全球 1–6 基础地图；
- 从 Geoapify 下载区域瓦片；
- 使用自定义 XYZ 瓦片服务；
- 导入本地已有瓦片；
- 生成 MBR + FAT32 的 raw `.img` 文件；
- 用 Balena Etcher 一键写入 SD 卡。

macOS 版本是原生 SwiftUI App：

![macOS 中文界面](images/usage-03.png)

Windows 版本是轻量 Python/Tkinter App，功能流程一致：

![macOS English UI example](images/usage-04.png)

> 说明：上图英文界面来自 macOS 版，用于展示中英文与三种地图来源。Windows 版界面布局不同，但核心功能一致。

## 3. 使用前需要准备

### 3.1 硬件

- 一台 macOS 或 Windows 电脑。
- 一张 SD 卡或 microSD 卡。
- SD 卡读卡器或拓展坞。
- 支持 MUI / Device UI 地图功能的 Meshtastic 设备。

建议 SD 卡容量：

| 场景 | 建议容量 |
| --- | --- |
| 只使用全球 1–6 基础地图 | 1GB 以内通常足够 |
| 城市级 7–13 | 1–4GB |
| 城区细节到 14–15 | 4–16GB |
| 大区域到 16 或更高 | 先看 App 内估算 |

### 3.2 软件

- MUI Map Builder。
- Balena Etcher：<https://etcher.balena.io/>
- 可选：Finder / Windows Explorer，用于检查 SD 卡内容。

### 3.3 地图数据 / API

根据导入方式准备下面之一：

1. Geoapify API Key。
2. 自定义 XYZ 瓦片服务地址。
3. 本地已有瓦片文件夹。

重要：不要使用 OpenStreetMap 官方公共瓦片服务器做批量离线下载。OSM 公共服务器主要给在线浏览使用，不适合批量生成离线地图。

## 4. 平台入口

### 4.1 macOS

查看：[macOS Guide](macos.md)

基本流程：

1. 打开 MUI Map Builder。
2. 拖动地图，让蓝色虚线框覆盖目标区域。
3. 设置最低和最高缩放等级。
4. 选择地图来源。
5. 点击“下载并生成 IMG”。
6. 用 Balena Etcher 写入 SD 卡。

### 4.2 Windows

查看：[Windows Guide](windows.md)

基本流程：

1. 打开 Windows 版 App。
2. 拖动地图选择区域，或手动输入边界。
3. 设置缩放等级。
4. 选择地图来源。
5. 点击“Build IMG”。
6. 用 Balena Etcher 写入 SD 卡。

## 5. SD 卡最终结构

App 会把地图打包成 MUI 可识别的结构：

```text
/maps/openstreetmap/1/0/0.png
/maps/openstreetmap/2/x/y.png
/maps/openstreetmap/3/x/y.png
...
/maps/openstreetmap/16/x/y.png
```

其中：

- `openstreetmap` 是地图样式名；
- `z` 是缩放等级；
- `x` 是瓦片横向编号；
- `y` 是瓦片纵向编号；
- 每张瓦片是 PNG 图片。

如果设备端没有自动显示，可以长按 MUI 的 Map 按钮，选择 `openstreetmap` 地图样式。

## 6. 缩放等级怎么选

| 场景 | 推荐缩放 | 说明 |
| --- | --- | --- |
| 全球基础图 | 1–6 | App 可自动包含 |
| 国家/省级查看 | 7–9 | 文件较少 |
| 城市全境 | 7–13 | 常用推荐 |
| 城市核心区 | 7–15 | 细节更多 |
| 小范围精细地图 | 7–16 | 文件数量增长很快 |

经验规则：最高缩放每增加 1 级，瓦片数量最多可能增加约 4 倍。

## 7. 三种导入瓦片方式

### 方式一：Geoapify 自动下载

这是推荐给普通用户的方式。

![Geoapify in app](images/usage-05.png)

需要准备：

- Geoapify API Key；
- 可联网的电脑；
- 足够的 Geoapify 请求额度。

Geoapify 免费计划截图示例：

![Geoapify free tier example](images/usage-08.png)

操作步骤：

1. 打开 MUI Map Builder。
2. 让蓝色虚线框覆盖目标区域。
3. 设置缩放等级，例如：
   - 深圳全市：7–13；
   - 深圳核心城区：7–15；
   - 某个公园或街区：7–16。
4. 地图来源选择 Geoapify。
5. 填入 Geoapify API Key。
6. 查看预计请求数和预计容量。
7. 点击生成 IMG。
8. 用 Balena Etcher 写入 SD 卡。

注意事项：

- 每张缺失瓦片通常消耗一次请求。
- 不要把 API Key 公开发到群里、截图里或 GitHub 仓库里。
- 如果同时选择本地瓦片文件夹，App 会先合并本地瓦片，再只下载缺失瓦片。

### 方式二：自定义 XYZ 瓦片服务

适合高级用户、自建瓦片服务器，或使用明确允许离线下载的第三方地图服务。

XYZ 模板必须包含：

```text
{z}
{x}
{y}
```

示例：

```text
https://example.com/tiles/{z}/{x}/{y}.png
```

如果服务需要 API Key，通常长这样：

```text
https://example.com/tiles/{z}/{x}/{y}.png?apiKey=YOUR_KEY
```

操作步骤：

1. 选择目标区域和缩放等级。
2. 地图来源选择“自定义 XYZ”。
3. 输入 XYZ 模板地址。
4. 确认地址里包含 `{z}`、`{x}`、`{y}`。
5. 查看预计请求数。
6. 生成 IMG。
7. 用 Balena Etcher 写入 SD 卡。

注意事项：

- 必须确认服务条款允许离线下载、缓存或批量请求。
- 如果服务有限速，建议缩小区域或降低最高缩放等级。
- 不建议使用 OSM 官方公共瓦片服务器。

### 方式三：导入本地瓦片文件夹

适合已经有瓦片包、别人给了瓦片文件、或你用其它工具提前下载好了地图。

支持下面三种目录结构：

```text
maps/style/z/x/y.png
```

例如：

```text
maps/openstreetmap/12/3421/1677.png
```

或者：

```text
style/z/x/y.png
```

例如：

```text
openstreetmap/12/3421/1677.png
```

或者最简单的：

```text
z/x/y.png
```

例如：

```text
12/3421/1677.png
```

操作步骤 A：只使用本地瓦片

1. 地图来源选择“仅使用本地瓦片 / Local Tiles Only”。
2. 点击选择本地瓦片文件夹。
3. 保持“包含全球 1–6 基础地图”开启。
4. 生成 IMG。
5. 用 Balena Etcher 写入 SD 卡。

操作步骤 B：本地瓦片 + 自动补缺

1. 选择目标区域和缩放等级。
2. 地图来源选择 Geoapify 或自定义 XYZ。
3. 选择本地瓦片文件夹。
4. 填入 API Key 或 XYZ 地址。
5. 生成 IMG。

App 会先合并本地文件，再下载缺失瓦片。

## 8. 用 Balena Etcher 写入 SD 卡

1. 打开 Balena Etcher。
2. 点击 “Flash from file”。
3. 选择 MUI Map Builder 生成的 `.img` 文件。
4. 点击 “Select target”。
5. 选择 SD 卡。
6. 点击 “Flash”。
7. 等待写入完成。
8. 安全弹出 SD 卡。
9. 插入 Meshtastic 设备。

重要：Etcher 会覆盖整张 SD 卡，卡里原来的内容会被清掉。

如果系统提示“无法读取磁盘”或要求初始化，通常不要初始化，先安全弹出再插回设备测试。

## 9. 设备端检查

1. 插入 SD 卡后，重启设备或刷新 MUI 状态。
2. 在 MUI 主屏幕找到 SD 卡图标，确认设备识别到 SD 卡。
3. 打开地图页面。
4. 如果空白，尝试缩放到你实际生成的级别。
5. 长按 Map 按钮，选择 `openstreetmap` 样式。

如果仍然不显示，优先检查：

- SD 卡是否被设备识别；
- 是否写入了正确的 `.img`；
- 路径是否是 `/maps/openstreetmap/z/x/y.png`；
- 当前 GPS/家位置是否在你生成的地图区域内；
- 当前缩放等级是否有对应瓦片。

## 10. 常见问题

### Q1：官方是不是必须用 img 烧录？

不是。官方本质上是让你把瓦片文件放进 SD 卡。`.img` 是这个 App 提供的一键写卡方案。

### Q2：如果用 Etcher 写 IMG，还需要先格式化 SD 卡吗？

不需要。Etcher 会直接覆盖分区表和文件系统。

### Q3：为什么要包含全球 1–6 基础地图？

1–6 是低缩放等级，负责全球/大区域视图。没有它的话，地图缩小后可能空白。

### Q4：为什么估算大小和最终 IMG 大小不完全一致？

估算使用平均每张瓦片大小计算，真实瓦片大小会因地图内容不同而变化。最终生成 `.img` 前，App 会按实际文件大小重新计算。

### Q5：别人怎么使用这个 App？

macOS 用户可以使用打包好的 `.app`。Windows 用户可以运行源码版，或在 Windows 上用 `build_windows_exe.bat` 打包 `.exe`。

macOS 如果没有正式签名，第一次打开可能需要：

1. 在 Finder 里右键 App；
2. 选择“打开”；
3. 再确认打开。

如果要面向陌生用户无提示分发，需要 Apple Developer ID 签名和公证。

## 11. 给普通用户的一句话说明

> 安装 MUI Map Builder，框选地图区域，选择缩放等级和地图来源，生成 `.img` 文件；然后用 Balena Etcher 把 `.img` 写入 SD 卡，插入 MUI 设备即可。不要使用 OSM 官方公共瓦片服务器批量下载。
