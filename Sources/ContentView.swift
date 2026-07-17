import SwiftUI

struct ContentView: View {
    @EnvironmentObject private var model: AppModel

    var body: some View {
        HSplitView {
            mapPane
                .frame(minWidth: 620)
            settingsPane
                .frame(minWidth: 360, idealWidth: 390, maxWidth: 430)
        }
        .navigationTitle(model.t("appTitle"))
    }

    private var mapPane: some View {
        ZStack {
            MapSelectorView(bounds: $model.bounds)
            RoundedRectangle(cornerRadius: 12)
                .stroke(Color.accentColor, style: StrokeStyle(lineWidth: 3, dash: [10, 7]))
                .background(Color.accentColor.opacity(0.05))
                .padding(54)
                .allowsHitTesting(false)
            VStack {
                Text(model.t("selectionHint"))
                    .font(.headline)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 7)
                    .background(.regularMaterial, in: Capsule())
                Spacer()
                Text(model.coordinateSummary)
                    .font(.system(.caption, design: .monospaced))
                    .padding(8)
                    .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 8))
            }
            .padding()
            .allowsHitTesting(false)
        }
    }

    private var settingsPane: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Text(model.t("offlineImage"))
                    .font(.title2.bold())

                GroupBox(model.t("zoomLevels")) {
                    VStack(alignment: .leading, spacing: 12) {
                        HStack {
                            Stepper("\(model.t("minimum"))：\(model.minZoom)", value: $model.minZoom, in: 7...16)
                            Stepper("\(model.t("maximum"))：\(model.maxZoom)", value: $model.maxZoom, in: model.minZoom...16)
                        }
                        Text(model.t("zoomAdvice"))
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    .padding(.vertical, 4)
                }

                GroupBox(model.t("sizeEstimate")) {
                    VStack(alignment: .leading, spacing: 10) {
                        Toggle(model.t("includeBase"), isOn: $model.includeBaseMap)
                        HStack {
                            Text(model.t("averageTile"))
                            Slider(value: $model.averageTileKB, in: 5...40, step: 1)
                            Text("\(Int(model.averageTileKB)) KB")
                                .frame(width: 52, alignment: .trailing)
                        }
                        LabeledContent(model.t("areaTiles"), value: model.estimate.tileCount.formatted())
                        LabeledContent(model.t("estimatedContent"), value: model.estimate.sizeText)
                        if model.estimate.estimatedBytes > 850_000_000 {
                            Label(model.t("cardWarning"), systemImage: "exclamationmark.triangle.fill")
                                .font(.caption)
                                .foregroundStyle(.orange)
                        }
                    }
                    .padding(.vertical, 4)
                }

                GroupBox(model.t("mapSource")) {
                    VStack(alignment: .leading, spacing: 9) {
                        Picker(model.t("provider"), selection: $model.providerChoice) {
                            ForEach(TileProviderChoice.allCases) { provider in
                                Text(model.providerName(provider)).tag(provider)
                            }
                        }
                        .pickerStyle(.menu)

                        if model.providerChoice == .geoapify {
                            SecureField(model.t("apiKey"), text: $model.geoapifyAPIKey)
                                .textFieldStyle(.roundedBorder)
                            Link(
                                model.t("getKey"),
                                destination: URL(string: "https://myprojects.geoapify.com/")!
                            )
                            .font(.caption)
                        } else if model.providerChoice == .custom {
                            TextField(model.t("customPlaceholder"), text: $model.sourceTemplate)
                                .textFieldStyle(.roundedBorder)
                        }

                        Text(model.providerHelp)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                        if model.providerChoice != .localOnly {
                            Text("\(model.t("requestCount"))：\(model.estimate.tileCount.formatted())")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }

                        Divider()

                        HStack {
                            Button(model.t("chooseLocal")) {
                                model.chooseLocalTileFolder()
                            }
                            if model.localTileFolder != nil {
                                Button(model.t("removeLocal"), role: .destructive) {
                                    model.removeLocalTileFolder()
                                }
                            }
                        }
                        if let folder = model.localTileFolder {
                            Text(folder.path)
                                .font(.caption.monospaced())
                                .lineLimit(2)
                                .textSelection(.enabled)
                            Text(
                                "\(model.t("localSelected"))：\(model.localTileFiles.formatted()) · " +
                                ByteCountFormatter.string(fromByteCount: model.localTileBytes, countStyle: .file)
                            )
                            .font(.caption)
                            .foregroundStyle(.secondary)
                        } else {
                            Text(model.t("localNone"))
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                        Text(model.t("localHelp"))
                            .font(.caption)
                            .foregroundStyle(.secondary)

                        if let warning = model.sourcePolicyWarning {
                            Label(warning, systemImage: "hand.raised.fill")
                                .font(.caption)
                                .foregroundStyle(.red)
                        }
                    }
                    .padding(.vertical, 4)
                }

                VStack(alignment: .leading, spacing: 10) {
                    ProgressView(value: model.progress)
                    Text(model.status)
                        .font(.callout)
                        .foregroundStyle(.secondary)
                        .textSelection(.enabled)
                    if model.downloadedBytes > 0 {
                        Text("\(model.t("downloaded"))：\(ByteCountFormatter.string(fromByteCount: model.downloadedBytes, countStyle: .file))")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    HStack {
                        Button {
                            model.buildImage()
                        } label: {
                            Label(model.t("downloadBuild"), systemImage: "externaldrive.badge.plus")
                        }
                        .buttonStyle(.borderedProminent)
                        .disabled(
                            model.isWorking ||
                            model.minZoom > model.maxZoom ||
                            model.sourcePolicyWarning != nil
                        )

                        if model.isWorking {
                            Button(model.t("cancel"), role: .destructive) {
                                model.cancel()
                            }
                        }
                    }
                }
            }
            .padding(20)
        }
    }
}
