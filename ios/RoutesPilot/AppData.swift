import Foundation
import MapboxMaps
import MapboxNavigationCore
import RouteCore

enum MapStyleChoice: String, CaseIterable, Identifiable {
    case standard2D, standard3D, satellite
    var id: String { rawValue }
    var title: String {
        switch self {
        case .standard2D: return "Standard 2D"
        case .standard3D: return "Standard 3D"
        case .satellite: return "Satellite"
        }
    }
    var symbol: String {
        switch self {
        case .standard2D: return "map"
        case .standard3D: return "building.2"
        case .satellite: return "globe.europe.africa"
        }
    }
}

/// Saved on the device. PilotModel reads the current values when it needs them.
struct NavigationPreferences: Equatable {
    var mapStyle: MapStyleChoice = .standard3D
    var darkMode = false
    var speedLimitAlarm = true
    var units: DistanceUnits = .miles
    var voice = true

    private static let defaults = UserDefaults.standard
    static var current: NavigationPreferences {
        var p = NavigationPreferences()
        if let raw = defaults.string(forKey: "pref.mapStyle"), let style = MapStyleChoice(rawValue: raw) { p.mapStyle = style }
        if let raw = defaults.string(forKey: "pref.units"), let units = DistanceUnits(rawValue: raw) { p.units = units }
        if defaults.object(forKey: "pref.darkMode") != nil { p.darkMode = defaults.bool(forKey: "pref.darkMode") }
        if defaults.object(forKey: "pref.speedLimitAlarm") != nil { p.speedLimitAlarm = defaults.bool(forKey: "pref.speedLimitAlarm") }
        if defaults.object(forKey: "pref.voice") != nil { p.voice = defaults.bool(forKey: "pref.voice") }
        return p
    }
    func save() {
        let d = Self.defaults
        d.set(mapStyle.rawValue, forKey: "pref.mapStyle"); d.set(units.rawValue, forKey: "pref.units")
        d.set(darkMode, forKey: "pref.darkMode"); d.set(speedLimitAlarm, forKey: "pref.speedLimitAlarm")
        d.set(voice, forKey: "pref.voice")
    }
}

@MainActor
final class AppData: ObservableObject {
    let catalogue: Catalogue?
    @Published var preferences = NavigationPreferences.current {
        didSet { preferences.save() }
    }
    @Published private(set) var history = PracticeHistory()
    @Published var savedCentreId: String? = UserDefaults.standard.string(forKey: "savedCentre") {
        didSet { UserDefaults.standard.set(savedCentreId, forKey: "savedCentre") }
    }
    private let historyURL = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("practice-history.json")

    init() {
        catalogue = Bundle.main.url(forResource: "catalogue", withExtension: "json")
            .flatMap { try? Data(contentsOf: $0) }
            .flatMap { try? JSONDecoder().decode(Catalogue.self, from: $0) }
        if let data = try? Data(contentsOf: historyURL), let saved = try? JSONDecoder().decode(PracticeHistory.self, from: data) {
            history = saved
        }
    }

    var savedCentre: TestCentre? { catalogue?.centres.first { $0.id == savedCentreId } }

    func log(routeId: String, finished: Bool, skippedSections: Int) {
        history.log(routeId: routeId, finished: finished, skippedSections: skippedSections, at: Date())
        persistHistory()
    }
    func resetHistory() { history.reset(); persistHistory() }
    private func persistHistory() {
        try? JSONEncoder().encode(history).write(to: historyURL, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
    }
}

/// The public Mapbox token is supplied at build time; a developer may override
/// it on the device from the pilot testing screen.
enum MapboxToken {
    static var value: String {
        #if DEBUG
        // Simulator screenshots in CI supply the token through the environment.
        if let automation = ProcessInfo.processInfo.environment["PILOT_AUTOMATION_TOKEN"], automation.hasPrefix("pk.") { return automation }
        #endif
        let bundled = (Bundle.main.object(forInfoDictionaryKey: "RoutesMapboxPublicToken") as? String ?? "")
            .trimmingCharacters(in: .whitespacesAndNewlines)
        if let stored = TokenStore.read(), stored.hasPrefix("pk.") { return stored }
        return bundled.hasPrefix("pk.") ? bundled : ""
    }
}

/// Debug-only launch options that open a screen for CI screenshots, e.g.
/// `--ui-tab=menu --ui-open=settings`. Release builds ignore them.
enum UISnapshot {
    static func value(_ key: String) -> String? {
        #if DEBUG
        let prefix = "--ui-\(key)="
        return ProcessInfo.processInfo.arguments.first { $0.hasPrefix(prefix) }.map { String($0.dropFirst(prefix.count)) }
        #else
        return nil
        #endif
    }
}

extension NavigationMapView {
    /// Applies the learner's chosen map style, light preset and camera pitch.
    func apply(_ preferences: NavigationPreferences) {
        guard let map = mapView.mapboxMap else { return }
        let uri: StyleURI = preferences.mapStyle == .satellite ? .satelliteStreets : .standard
        if map.styleURI != uri { map.styleURI = uri }
        applyStandardConfiguration(preferences)
        if let source = navigationCamera.viewportDataSource as? MobileViewportDataSource {
            source.options.followingCameraOptions.defaultPitch = preferences.mapStyle == .standard3D ? 45 : 0
        }
    }
    /// Standard style settings; harmless before the style has loaded, and
    /// re-applied by the caller when it does.
    func applyStandardConfiguration(_ preferences: NavigationPreferences) {
        guard preferences.mapStyle != .satellite, let map = mapView.mapboxMap else { return }
        try? map.setStyleImportConfigProperty(for: "basemap", config: "lightPreset", value: preferences.darkMode ? "night" : "day")
        try? map.setStyleImportConfigProperty(for: "basemap", config: "show3dObjects", value: preferences.mapStyle == .standard3D)
    }
}
