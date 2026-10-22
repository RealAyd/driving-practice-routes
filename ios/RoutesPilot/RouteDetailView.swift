import RouteCore
import SwiftUI

struct RouteDetailView: View {
    @State var route: CatalogueRoute
    @EnvironmentObject private var model: PilotModel
    @EnvironmentObject private var data: AppData
    @State private var showSettings = false
    @State private var confirmStart = false

    private var prepared: Bool {
        model.ready && model.isLiveMode && model.currentRoute == route && model.provider != nil
    }

    var body: some View {
        VStack(spacing: 0) {
            ZStack(alignment: .topLeading) {
                if prepared {
                    RoutePreview(model: model, preferences: data.preferences)
                        .id("\(route.id)-\(data.preferences.mapStyle.rawValue)-\(data.preferences.darkMode)")
                } else {
                    Rectangle().fill(Color(uiColor: .secondarySystemBackground))
                        .overlay {
                            VStack(spacing: 10) {
                                if model.preparing { ProgressView() }
                                Text(model.preparing ? "Preparing route…" : model.status)
                                    .font(.subheadline).foregroundStyle(.secondary)
                                    .multilineTextAlignment(.center).padding(.horizontal, 32)
                                if !model.preparing {
                                    Button("Try again") { Task { await prepare(force: true) } }
                                }
                            }
                        }
                }
                Button { showSettings = true } label: {
                    Image(systemName: "gearshape.fill").font(.title2).padding(12)
                        .background(.regularMaterial, in: Circle())
                }
                .accessibilityLabel("Navigation settings")
                .padding(16)
            }
            .frame(maxHeight: .infinity)

            VStack(alignment: .leading, spacing: 10) {
                HStack(alignment: .firstTextBaseline) {
                    Text(route.name).font(.title3.bold())
                    Spacer()
                    RouteStatusChip(route: route)
                }
                Text(route.summary).font(.subheadline).foregroundStyle(.secondary)
                HStack(spacing: 16) {
                    if prepared, let metres = model.routeLengthMetres {
                        Label(data.preferences.units.length(metres), systemImage: "road.lanes")
                    }
                    if prepared, let seconds = model.routeDurationSeconds {
                        Label("\(Int((seconds / 60).rounded())) min", systemImage: "clock")
                    }
                    Label(RouteRow.historyText(data.history.record(for: route.id)), systemImage: "checkmark.circle")
                }
                .font(.footnote).foregroundStyle(.secondary)
                if prepared, !model.status.isEmpty, !model.status.hasPrefix("Draft route ready") {
                    Text(model.status).font(.footnote).foregroundStyle(.orange)
                }
                HStack(spacing: 12) {
                    arrow(-1, systemImage: "chevron.left", label: "Previous route")
                    Button { confirmStart = true } label: {
                        Label("Navigate", systemImage: "location.north.fill")
                            .font(.headline).frame(maxWidth: .infinity).padding(.vertical, 14)
                    }
                    .buttonStyle(.borderedProminent).tint(.teal)
                    .disabled(!prepared)
                    arrow(1, systemImage: "chevron.right", label: "Next route")
                }
            }
            .padding(20)
            .background(.background)
        }
        .navigationTitle(route.name)
        .navigationBarTitleDisplayMode(.inline)
        .task(id: route.id) { await prepare(force: false) }
        .sheet(isPresented: $showSettings) {
            NavigationStack { NavigationSettingsView() }.presentationDetents([.medium, .large])
        }
        .alert("Before you start", isPresented: $confirmStart) {
            Button("We're parked safely – start") { model.start() }
            Button("Cancel", role: .cancel) {}
        } message: {
            Text("Review the route with your supervising driver. If you're away from the start, the app guides you there first. The driver must not use the phone while driving.")
        }
    }

    private func arrow(_ offset: Int, systemImage: String, label: String) -> some View {
        let target = data.catalogue?.route(after: route, offset: offset)
        return Button { if let target { route = target } } label: {
            Image(systemName: systemImage).font(.headline).frame(width: 48, height: 48)
        }
        .buttonStyle(.bordered).tint(.teal).clipShape(Circle())
        .disabled(target == nil)
        .accessibilityLabel(label)
    }

    private func prepare(force: Bool) async {
        guard !model.driving, force || !prepared else { return }
        await model.prepare(token: MapboxToken.value, simulated: false, route: route)
        #if DEBUG
        // CI evidence that this route's data loads in the navigation engine.
        if UISnapshot.value("route") == route.id {
            let report: [String: Any] = ["routeId": route.id, "ready": model.ready && model.currentRoute == route,
                                         "status": model.status, "lengthMetres": model.routeLengthMetres ?? 0,
                                         "sections": model.session?.original.count ?? 0]
            if let data = try? JSONSerialization.data(withJSONObject: report),
               let dir = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first {
                try? data.write(to: dir.appendingPathComponent("ui-route-check.json"), options: .atomic)
            }
        }
        #endif
    }
}

struct NavigationSettingsView: View {
    @EnvironmentObject private var data: AppData
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        Form {
            Section("Map") {
                HStack(spacing: 12) {
                    ForEach(MapStyleChoice.allCases) { style in
                        Button { data.preferences.mapStyle = style } label: {
                            VStack(spacing: 8) {
                                Image(systemName: style.symbol).font(.title2)
                                    .frame(maxWidth: .infinity, minHeight: 56)
                                    .background(Color.teal.opacity(data.preferences.mapStyle == style ? 0.2 : 0.06),
                                                in: RoundedRectangle(cornerRadius: 12))
                                    .overlay(RoundedRectangle(cornerRadius: 12)
                                        .stroke(data.preferences.mapStyle == style ? Color.teal : .clear, lineWidth: 2))
                                Text(style.title).font(.caption.weight(data.preferences.mapStyle == style ? .bold : .regular))
                            }
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(data.preferences.mapStyle == style ? .isSelected : [])
                    }
                }.padding(.vertical, 6)
                Toggle(isOn: $data.preferences.darkMode) { Label("Dark map", systemImage: "moon.fill") }
                    .disabled(data.preferences.mapStyle == .satellite)
            }
            Section {
                Toggle(isOn: $data.preferences.voice) { Label("Spoken directions", systemImage: "speaker.wave.2.fill") }
                Toggle(isOn: $data.preferences.speedLimitAlarm) { Label("Speed limit reminder", systemImage: "exclamationmark.circle.fill") }
                Picker("Distances", selection: $data.preferences.units) {
                    Text("Miles").tag(DistanceUnits.miles)
                    Text("Kilometres").tag(DistanceUnits.kilometres)
                }.pickerStyle(.segmented)
            } header: {
                Text("Guidance")
            } footer: {
                Text("The speed limit reminder uses Mapbox road data, which may be missing or out of date. Always follow the signs.")
            }
        }
        .navigationTitle("Navigation Settings")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } } }
    }
}
