import CoreLocation
import RouteCore
import SwiftUI
import UIKit

struct AppRootView: View {
    @StateObject private var model = PilotModel()
    @StateObject private var data = AppData()
    @StateObject private var accounts = AccountStore()
    @State private var tab = UISnapshot.value("tab") ?? "centres"

    var body: some View {
        TabView(selection: $tab) {
            TestCentresView()
                .tabItem { Label("Test Centres", systemImage: "building.columns") }.tag("centres")
            MyRoutesView()
                .tabItem { Label("My Routes", systemImage: "car") }.tag("routes")
            MenuView()
                .tabItem { Label("Menu", systemImage: "line.3.horizontal") }.tag("menu")
        }
        .tint(.teal)
        .environmentObject(model)
        .environmentObject(data)
        .environmentObject(accounts)
        .onOpenURL { accounts.handle($0) }
        .fullScreenCover(isPresented: $model.driving) {
            PilotDrive(model: model).environmentObject(data)
        }
        .task {
            accounts.refresh()
            model.onPracticeLogged = { [weak appData = data] id, finished, skipped in
                appData?.log(routeId: id, finished: finished, skippedSections: skipped)
            }
            if ProcessInfo.processInfo.arguments.contains("--recovery-check") {
                await model.automaticRecoveryCheck(token: ProcessInfo.processInfo.environment["PILOT_AUTOMATION_TOKEN"] ?? "")
            }
        }
    }
}

struct TestCentresView: View {
    @EnvironmentObject private var data: AppData
    @State private var query = ""
    @State private var path = NavigationPath()

    var body: some View {
        NavigationStack(path: $path) {
            List {
                // Last known position only; this list never asks for location.
                let here = CLLocationManager().location?.coordinate.point
                let rows = data.catalogue?.centres(matching: query, near: here) ?? []
                Section {
                    ForEach(rows, id: \.centre.id) { row in
                        NavigationLink(value: row.centre) {
                            CentreRow(centre: row.centre, metres: row.metres,
                                      routeCount: data.catalogue?.routes(for: row.centre).count ?? 0,
                                      saved: data.savedCentreId == row.centre.id)
                        }
                    }
                } footer: {
                    Text(rows.isEmpty ? "No matching test centre yet." :
                         "More test centres are added once their practice routes have been prepared and reviewed.")
                }
            }
            .searchable(text: $query, prompt: "Postcode, test centre or town")
            .navigationTitle("Test Centres")
            .routeDestinations()
        }
        .onAppear {
            guard path.isEmpty, let open = UISnapshot.value("open"), let centre = data.catalogue?.centres.first else { return }
            path.append(centre)
            let routes = data.catalogue?.routes(for: centre) ?? []
            if open == "route", let route = routes.first(where: { $0.id == UISnapshot.value("route") }) ?? routes.first { path.append(route) }
        }
    }
}

struct CentreRow: View {
    let centre: TestCentre
    let metres: Double?
    let routeCount: Int
    let saved: Bool
    @EnvironmentObject private var data: AppData

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(centre.name).font(.headline)
                if saved { Image(systemName: "star.fill").foregroundStyle(.yellow).accessibilityLabel("Your test centre") }
            }
            Text("\(centre.address), \(centre.postcode)").font(.subheadline).foregroundStyle(.secondary)
            HStack(spacing: 12) {
                Label("\(routeCount) route\(routeCount == 1 ? "" : "s")", systemImage: "point.topleft.down.curvedto.point.bottomright.up")
                if let metres { Label(data.preferences.units.length(metres) + " away", systemImage: "location") }
            }.font(.caption).foregroundStyle(.secondary)
        }.padding(.vertical, 4)
    }
}

enum RouteFilter: String, CaseIterable, Identifiable {
    case all = "All routes", toPractise = "To practise", completed = "Completed"
    var id: String { rawValue }
}

struct CentreView: View {
    let centre: TestCentre
    @EnvironmentObject private var data: AppData
    @State private var filter = RouteFilter.all

    var body: some View {
        let routes = (data.catalogue?.routes(for: centre) ?? []).filter { route in
            let done = data.history.record(for: route.id).completions > 0
            switch filter {
            case .all: return true
            case .toPractise: return !done
            case .completed: return done
            }
        }
        List {
            Section {
                VStack(alignment: .leading, spacing: 6) {
                    Text("\(centre.address), \(centre.postcode)")
                    if let note = centre.locationNote { Text(note).font(.caption).foregroundStyle(.secondary) }
                }
                Button {
                    data.savedCentreId = data.savedCentreId == centre.id ? nil : centre.id
                } label: {
                    Label(data.savedCentreId == centre.id ? "Your test centre" : "Save as my test centre",
                          systemImage: data.savedCentreId == centre.id ? "star.fill" : "star")
                }
            }
            Section {
                Picker("Show", selection: $filter) {
                    ForEach(RouteFilter.allCases) { Text($0.rawValue).tag($0) }
                }.pickerStyle(.segmented)
                if routes.isEmpty {
                    Text(filter == .completed ? "No routes completed yet." : "Nothing left to practise here. Well done.")
                        .foregroundStyle(.secondary)
                }
                ForEach(routes) { route in
                    NavigationLink(value: route) { RouteRow(route: route, record: data.history.record(for: route.id)) }
                }
            } header: {
                Text("Practice routes")
            } footer: {
                Text("Practice routes are drafts around the test centre, not official DVSA test routes. Check road conditions and restrictions with your supervising driver.")
            }
        }
        .navigationTitle(centre.name)
    }
}

struct RouteRow: View {
    let route: CatalogueRoute
    let record: RouteRecord

    var body: some View {
        HStack(spacing: 14) {
            Image(systemName: RouteRow.symbol(for: route.vehicleKind)).font(.title3).foregroundStyle(.teal).frame(width: 30)
                .accessibilityLabel(route.vehicleKind.label)
            VStack(alignment: .leading, spacing: 4) {
                Text(route.name).font(.headline)
                Text(route.summary).font(.subheadline).foregroundStyle(.secondary)
                HStack(spacing: 8) {
                    RouteStatusChip(route: route)
                    Text(RouteRow.historyText(record)).font(.caption).foregroundStyle(.secondary)
                }
            }
            Spacer()
            CompletionBadge(count: record.completions)
        }.padding(.vertical, 4)
    }

    /// The first symbol this iOS version has (the motorcycle symbol is not on every version).
    static func symbol(for kind: VehicleKind) -> String {
        kind.symbolNames.first { UIImage(systemName: $0) != nil } ?? "car.fill"
    }

    static func historyText(_ record: RouteRecord) -> String {
        guard let last = record.lastDriven else { return "Not yet driven" }
        let date = last.formatted(.dateTime.day().month(.abbreviated))
        let skipped = record.lastSkippedSections > 0 ? " · \(record.lastSkippedSections) skipped" : ""
        return (record.lastFinished ? "Completed " : "Stopped early ") + date + skipped
    }
}

/// Draft, test-only, approved (not road-verified) or road-verified.
struct RouteStatusChip: View {
    let route: CatalogueRoute
    var body: some View {
        if route.fieldVerified { StatusChip(text: "Road-verified", colour: .green) }
        else if route.approved { StatusChip(text: "Approved · not road-verified", colour: .blue) }
        else if route.testOnly { StatusChip(text: "Test only · not approved", colour: .purple) }
        else { StatusChip(text: "Draft", colour: .orange) }
    }
}

struct StatusChip: View {
    let text: String
    let colour: Color
    var body: some View {
        Text(text).font(.caption2.bold()).padding(.horizontal, 6).padding(.vertical, 2)
            .background(colour.opacity(0.18), in: Capsule()).foregroundStyle(colour)
    }
}

struct CompletionBadge: View {
    let count: Int
    var body: some View {
        ZStack {
            if count > 0 {
                Circle().fill(Color.green).frame(width: 34, height: 34)
                Text("\(count)").font(.subheadline.bold()).foregroundStyle(.white)
            } else {
                Circle().stroke(Color.secondary.opacity(0.35), lineWidth: 2).frame(width: 30, height: 30)
            }
        }
        .accessibilityLabel(count > 0 ? "Completed \(count) times" : "Not yet completed")
    }
}

struct MyRoutesView: View {
    @EnvironmentObject private var data: AppData

    var body: some View {
        NavigationStack {
            List {
                Section("Your test centre") {
                    if let centre = data.savedCentre {
                        NavigationLink(value: centre) {
                            CentreRow(centre: centre, metres: nil,
                                      routeCount: data.catalogue?.routes(for: centre).count ?? 0, saved: true)
                        }
                    } else {
                        Text("Find your test centre in Test Centres and tap Save as my test centre.")
                            .foregroundStyle(.secondary)
                    }
                }
                Section {
                    let driven = (data.catalogue?.routes ?? [])
                        .filter { data.history.record(for: $0.id).lastDriven != nil }
                        .sorted { (data.history.record(for: $0.id).lastDriven ?? .distantPast) > (data.history.record(for: $1.id).lastDriven ?? .distantPast) }
                    if driven.isEmpty {
                        Text("Routes you practise with live GPS appear here, with what you completed and any sections skipped after a missed turn.")
                            .foregroundStyle(.secondary)
                    }
                    ForEach(driven) { route in
                        NavigationLink(value: route) { RouteRow(route: route, record: data.history.record(for: route.id)) }
                    }
                } header: {
                    Text("Practice history")
                } footer: {
                    Text("Kept only on this iPhone.")
                }
            }
            .navigationTitle("My Routes")
            .routeDestinations()
        }
    }
}

extension View {
    func routeDestinations() -> some View {
        navigationDestination(for: TestCentre.self) { CentreView(centre: $0) }
            .navigationDestination(for: CatalogueRoute.self) { RouteDetailView(route: $0) }
    }
}
