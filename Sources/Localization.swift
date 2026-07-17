import Foundation

enum AppLanguage: String, CaseIterable, Identifiable {
    case chinese = "zh-Hans"
    case english = "en"

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .chinese: return "中文"
        case .english: return "English"
        }
    }
}

enum L10n {
    static func text(_ key: String, language: AppLanguage) -> String {
        let values: [String: (String, String)] = [
            "appTitle": ("MUI 地图制作器", "MUI Map Builder"),
            "selectionHint": ("蓝色虚线框内为下载区域", "The blue dashed box is the download area"),
            "offlineImage": ("离线地图镜像", "Offline Map Image"),
            "zoomLevels": ("缩放等级", "Zoom Levels"),
            "minimum": ("最低", "Minimum"),
            "maximum": ("最高", "Maximum"),
            "zoomAdvice": ("建议：城市全境 7–13，常用城区 14–15，局部区域 16。", "Suggested: whole city 7–13, common areas 14–15, local detail 16."),
            "sizeEstimate": ("容量估算", "Size Estimate"),
            "includeBase": ("包含全球 1–6 基础地图", "Include global zoom 1–6 base map"),
            "averageTile": ("平均每张", "Average tile"),
            "areaTiles": ("区域瓦片", "Area tiles"),
            "estimatedContent": ("预计 IMG 内容", "Estimated IMG content"),
            "cardWarning": ("1 GB 卡可能不足，建议缩小区域或降低最高等级。", "A 1 GB card may be too small. Reduce the area or maximum zoom."),
            "mapSource": ("地图与本地瓦片", "Map Source & Local Tiles"),
            "provider": ("服务商", "Provider"),
            "apiKey": ("Geoapify API Key", "Geoapify API Key"),
            "getKey": ("免费获取 Geoapify API Key", "Get a free Geoapify API Key"),
            "requestCount": ("预计请求数", "Estimated requests"),
            "customPlaceholder": ("https://…/{z}/{x}/{y}.png", "https://…/{z}/{x}/{y}.png"),
            "chooseLocal": ("选择本地瓦片文件夹…", "Choose Local Tile Folder…"),
            "removeLocal": ("移除本地瓦片", "Remove Local Tiles"),
            "localNone": ("未选择本地瓦片。", "No local tile folder selected."),
            "localSelected": ("本地瓦片", "Local tiles"),
            "localHelp": ("支持 maps/样式/z/x/y.png、样式/z/x/y.png 或直接 z/x/y.png。先合并本地文件，再仅下载缺失瓦片。", "Supports maps/style/z/x/y.png, style/z/x/y.png, or direct z/x/y.png. Local files are merged first; only missing tiles are downloaded."),
            "downloadBuild": ("下载并生成 IMG", "Download & Build IMG"),
            "cancel": ("取消", "Cancel"),
            "downloaded": ("本次已下载", "Downloaded this run"),
            "settingsTitle": ("设置", "Settings"),
            "language": ("界面语言", "Interface Language"),
            "languageRestart": ("语言切换立即生效。", "Language changes apply immediately."),
            "geoapifyProvider": ("Geoapify（推荐）", "Geoapify (Recommended)"),
            "customProvider": ("自定义 XYZ", "Custom XYZ"),
            "localProvider": ("仅使用本地瓦片", "Local Tiles Only"),
            "geoapifyHelp": ("允许按其条款缓存和保存瓦片；请留意账户请求配额。", "Caching and storage are allowed under its terms; watch your account quota."),
            "customHelp": ("适合自建服务器或明确允许离线下载的服务商。", "For self-hosted servers or providers that explicitly allow offline downloads."),
            "localOnlyHelp": ("不发起网络瓦片请求，只把本地瓦片与全球 1–6 基础图打包。", "Makes no network tile requests; packages local tiles with the global zoom 1–6 base map."),
            "needAPIKey": ("请输入 Geoapify API Key。每张缺失瓦片消耗一次地图请求。", "Enter a Geoapify API Key. Each missing tile uses one map request."),
            "badXYZ": ("自定义 XYZ 地址必须包含 {z}、{x}、{y}。", "The custom XYZ URL must contain {z}, {x}, and {y}."),
            "needLocal": ("请选择本地瓦片文件夹。", "Choose a local tile folder."),
            "initialStatus": ("调整地图，使蓝色选区覆盖目标区域。", "Move and zoom the map so the blue box covers your target area."),
            "preparing": ("准备任务目录…", "Preparing the job folder…"),
            "baseMap": ("下载并合并 Meshtastic 官方全球 1–6 基础地图…", "Downloading and merging the official Meshtastic global zoom 1–6 base map…"),
            "mergeLocal": ("合并本地瓦片…", "Merging local tiles…"),
            "startDownload": ("开始下载区域瓦片…", "Starting regional tile download…"),
            "downloadTiles": ("下载瓦片", "Downloading tiles"),
            "buildImage": ("计算实际文件大小并生成 MBR + FAT32 镜像…", "Calculating actual size and building the MBR + FAT32 image…"),
            "complete": ("完成，可用 Balena Etcher 烧录", "Complete. Ready to flash with Balena Etcher"),
            "cancelled": ("任务已取消。", "Task cancelled."),
            "failed": ("失败", "Failed"),
            "north": ("北", "N"),
            "south": ("南", "S"),
            "east": ("东", "E"),
            "west": ("西", "W")
        ]
        let pair = values[key] ?? (key, key)
        return language == .chinese ? pair.0 : pair.1
    }
}
