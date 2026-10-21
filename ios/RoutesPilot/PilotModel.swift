import AVFoundation
import Combine
import CoreLocation
import Foundation
import MapboxDirections
import MapboxMaps
import MapboxNavigationCore
import RouteCore
import UIKit

struct RouteSeed: Decodable {
    struct Checkpoint: Decodable { let name: String; let point: RouteCore.Point; let heading: Double }
    let title: String
    let checkpoints: [Checkpoint]
    static func load() throws -> RouteSeed {
        guard let url = Bundle.main.url(forResource: "brentwood-pilot", withExtension: "json") else { throw PilotError.route }
        return try JSONDecoder().decode(Self.self, from: Data(contentsOf: url))
    }
}
enum PilotError: Error { case route }
struct TestEvent: Codable { let seconds: Int; let event: String; let leg: Int }
struct TestEvidence: Codable {
    let pilot = "brentwood-warley-eagle-v1"
    let simulated: Bool
    let endedAt: Date
    let completedLegs: [Int]
    let skipped: [SkippedSection]
    let events: [TestEvent]
}

@MainActor
final class PilotModel: NSObject, ObservableObject, CLLocationManagerDelegate {
    @Published var status = "Start with a simulated drive, then test the same build on your iPhone."
    @Published var preparing = false
    @Published var ready = false
    @Published var driving = false
    @Published var evidenceURL: URL?
    @Published var instruction = "Follow the practice route"
    @Published var distanceToTurn = ""
    private(set) var provider: MapboxNavigationProvider?
    private(set) var originalRoutes: NavigationRoutes?
    private(set) var session: PracticeSession?
    private let locationManager = CLLocationManager()
    private var latest: CLLocation?
    private var simulated = true
    private var subscriptions: Set<AnyCancellable> = []
    private var recoveryTask: Task<Void, Never>?
    private var timer: Timer?
    private var events: [TestEvent] = []
    private var startedAt = Date()
    private var gpsSuspended = false
    private var sdkOffRoute = false
    private let announcements = AVSpeechSynthesizer()
    private var generation = UUID()
    private var lastRecoveryAttempt = Date.distantPast

    override init() {
        super.init()
        locationManager.delegate = self
        locationManager.desiredAccuracy = kCLLocationAccuracyBestForNavigation
        locationManager.activityType = .automotiveNavigation
        locationManager.distanceFilter = kCLDistanceFilterNone
        locationManager.pausesLocationUpdatesAutomatically = false
    }

    func invalidate() {
        guard !driving else { return }
        generation = UUID(); ready = false; originalRoutes = nil; session = nil
        subscriptions.removeAll(); provider?.mapboxNavigation.tripSession().setToIdle(); provider = nil
        locationManager.stopUpdatingLocation()
        latest = nil
    }

    func prepare(token input: String, simulated: Bool) async {
        guard !preparing, !driving else { return }
        invalidate()
        let token = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard token.hasPrefix("pk."), token.count > 40 else { status = "Enter a public Mapbox token beginning pk. Secret sk. tokens cannot be used in the app."; return }
        preparing = true
        defer {
            preparing = false
            if !ready { locationManager.stopUpdatingLocation() }
        }
        self.simulated = simulated
        let requestGeneration = generation
        status = "Requesting the draft route from Mapbox…"
        do {
            let seed = try RouteSeed.load()
            MapboxOptions.accessToken = token
            // Local speech keeps the pilot independent of a cloud voice request.
            let routing = RoutingConfig(datasetProfileIdentifier: .automobile,
                alternativeRoutesDetectionConfig: nil, fasterRouteDetectionConfig: nil,
                rerouteConfig: .init(detectsReroute: false), routeRefreshPeriod: nil,
                routingProviderSource: .online, prefersOnlineRoute: false)
            let config = CoreConfig(credentials: .init(accessToken: token), routingConfig: routing,
                locationSource: simulated ? .simulation(initialLocation: CLLocation(latitude: seed.checkpoints[0].point.latitude, longitude: seed.checkpoints[0].point.longitude)) : .live,
                locale: Locale(identifier: "en_GB"), disableBackgroundTrackingLocation: false,
                predictiveCacheConfig: nil, multilegAdvancing: .manually { _ in false }, ttsConfig: .localOnly)
            let provider = MapboxNavigationProvider(coreConfig: config)
            self.provider = provider
            if !simulated {
                locationManager.requestWhenInUseAuthorization()
                locationManager.allowsBackgroundLocationUpdates = true
                locationManager.startUpdatingLocation()
            }
            let waypoints = seed.checkpoints.map { c -> Waypoint in
                var w = Waypoint(coordinate: c.point.coordinate, name: c.name)
                w.heading = c.heading; w.headingAccuracy = 45
                return w
            }
            let options = routeOptions(waypoints)
            let result = await provider.mapboxNavigation.routingProvider().calculateRoutes(options: options).result
            guard requestGeneration == generation else { return }
            guard case .success(let routes) = result else {
                if case .failure(let error) = result {
                    // Only expose a numeric code; SDK descriptions may contain request URLs and tokens.
                    status = "Mapbox route request failed (code \((error as NSError).code)). Check public token access and internet connection."
                } else {
                    status = "Mapbox could not prepare the route."
                }
                return
            }
            guard routes.waypoints.count == seed.checkpoints.count,
                  zip(routes.waypoints, seed.checkpoints).allSatisfy({ $0.coordinate.point.distance(to: $1.point) <= 25 }) else {
                status = "A checkpoint snapped too far from its road position. Route review is required."; return
            }
            let legs = routes.mainRoute.route.legs.map(path)
            session = try PracticeSession(legs: legs)
            originalRoutes = routes
            TokenStore.save(token)
            ready = true
            status = String(format: "Draft route ready · %.1f miles · %d sections. Review the preview before starting.", session!.total / 1609.344, legs.count)
        } catch { status = "The route geometry could not be validated. No drive has started." }
    }

    private func routeOptions(_ waypoints: [Waypoint]) -> NavigationRouteOptions {
        let options = NavigationRouteOptions(waypoints: waypoints, profileIdentifier: .automobile)
        options.waypoints = options.waypoints.map { var w = $0; w.coordinateAccuracy = 20; return w }
        options.locale = Locale(identifier: "en_GB")
        options.unitMeasurementSystem = .imperial
        options.includesAlternativeRoutes = false
        options.refreshingEnabled = false
        options.allowsUTurnAtWaypoint = false
        options.roadClassesToAvoid = [.motorway, .ferry, .toll]
        return options
    }

    func start() {
        guard ready, originalRoutes != nil, provider != nil else { return }
        if !simulated {
            guard locationManager.authorizationStatus == .authorizedWhenInUse || locationManager.authorizationStatus == .authorizedAlways else {
                status = "Enable location access in iPhone Settings before a GPS test."; return
            }
            guard locationManager.accuracyAuthorization == .fullAccuracy else {
                status = "Enable Precise Location in iPhone Settings before a GPS test."; return
            }
            guard let latest else {
                status = "Waiting for an iPhone GPS fix. Stay parked safely at the route start."; return
            }
            let age = Date().timeIntervalSince(latest.timestamp)
            guard age >= -2, age < 8 else {
                status = "GPS position is stale. Wait for a fresh fix with a clear view of the sky."; return
            }
            guard latest.horizontalAccuracy.isFinite, latest.horizontalAccuracy >= 0 else {
                status = "Waiting for a valid GPS accuracy reading."; return
            }
            guard latest.horizontalAccuracy <= 25 else {
                status = "GPS accuracy is not yet sufficient (±\(Int(latest.horizontalAccuracy.rounded())) m; need 25 m or better)."; return
            }
            guard let start = session?.original.first?.points.first,
                  latest.coordinate.point.distance(to: start) < 50 else {
                status = "You are outside the Warley Hill start area (need to be within 50 m). The draft will not navigate to the start."; return
            }
        }
        startedAt = Date(); events = []; evidenceURL = nil; gpsSuspended = false
        record("started"); driving = true; sdkOffRoute = false
        status = simulated ? "SIMULATION · following the original route" : "Following the original practice route"
        let navigation = provider!.mapboxNavigation
        navigation.tripSession().session.receive(on: DispatchQueue.main).sink { [weak self] session in
            self?.sdkOffRoute = session.state == .activeGuidance(.offRoute)
        }.store(in: &subscriptions)
        navigation.navigation().voiceInstructions.receive(on: DispatchQueue.main).sink { [weak self] state in
            guard let self, !self.gpsSuspended, self.session?.phase != .planning, self.session?.phase != .holding, self.session?.phase != .finished else { return }
            self.instruction = state.spokenInstruction.text
        }.store(in: &subscriptions)
        navigation.navigation().routeProgress.receive(on: DispatchQueue.main).sink { [weak self] state in
            guard let self, !self.gpsSuspended, self.session?.phase != .planning, self.session?.phase != .holding, self.session?.phase != .finished else { return }
            guard let remaining = state?.routeProgress.currentLegProgress.currentStepProgress.distanceRemaining else { return }
            let yards = remaining * 1.093613
            self.distanceToTurn = yards < 176 ? "\(Int((yards / 10).rounded()) * 10) yards" : String(format: "%.1f miles", remaining / 1609.344)
        }.store(in: &subscriptions)
        provider!.routeVoiceController.speechSynthesizer.muted = false
        navigation.tripSession().startActiveGuidance(with: originalRoutes!, startLegIndex: 0)
        if simulated {
            provider!.mapboxNavigation.navigation().locationMatching
                .receive(on: DispatchQueue.main).sink { [weak self] state in self?.receive(state.location) }
                .store(in: &subscriptions)
        }
        timer = Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.tick() }
        }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard let location = locations.last else { return }
        Task { @MainActor [weak self] in
            guard let self, !self.simulated else { return }
            if self.driving { self.receive(location) } else { self.latest = location }
        }
    }
    nonisolated func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
        Task { @MainActor [weak self] in
            guard let self else { return }
            if self.driving { self.suspendGPS() } else { self.status = "GPS unavailable. Check iPhone location permissions." }
        }
    }
    private func receive(_ location: CLLocation) {
        guard driving, session?.phase != .finished else { return }
        if let previous = latest, location.timestamp <= previous.timestamp { return }
        latest = location
        let now = Date().timeIntervalSince1970
        let f = qualityFix(location)
        let event = session?.update(f, now: now, offRoute: sdkOffRoute) ?? .none
        if event == .poorGPS { suspendGPS(); return }
        if gpsSuspended, f.usable(now: now) {
            gpsSuspended = false; record("gps_recovered")
            provider?.routeVoiceController.speechSynthesizer.muted = session?.phase == .planning || session?.phase == .holding
            updateStatus()
        }
        switch event {
        case .needsRecovery:
            record("deviation_confirmed")
            muteGuidance()
            announce("Finding a way back to your practice route. Continue safely and follow road signs.")
            recover()
        case .rejoined(let leg):
            announcements.stopSpeaking(at: .immediate)
            recoveryTask?.cancel(); recoveryTask = nil
            guard let originalRoutes else { return }
            provider?.mapboxNavigation.tripSession().startActiveGuidance(with: originalRoutes, startLegIndex: leg)
            provider?.routeVoiceController.speechSynthesizer.muted = false
            record("rejoined_original"); updateStatus()
        case .legAdvanced(let leg):
            provider?.mapboxNavigation.navigation().switchLeg(newLegIndex: leg)
            record("checkpoint_passed"); updateStatus()
        case .finished:
            record("finished")
            provider?.routeVoiceController.speechSynthesizer.muted = true
            provider?.routeVoiceController.speechSynthesizer.interruptSpeaking()
            instruction = "Practice route complete"
            distanceToTurn = ""
            announce("Practice route complete. Stop only where it is safe and legal.")
            provider?.mapboxNavigation.tripSession().setToIdle()
            updateStatus(); saveEvidence()
        default: break
        }
    }

    // The SDK simulator can publish an unspecified horizontal accuracy. Its
    // positions are synthetic, so preserve their timestamp and geometry but
    // apply a simulation-only accuracy value. Live GPS is never altered.
    private func qualityFix(_ location: CLLocation) -> Fix {
        let raw = location.fix
        guard simulated else { return raw }
        return Fix(point: raw.point, time: raw.time, accuracy: 5,
                   course: raw.course, speed: raw.speed)
    }

    private func tick() {
        guard driving, session?.phase != .finished else { return }
        if latest.map({ !qualityFix($0).usable(now: Date().timeIntervalSince1970) }) ?? true { suspendGPS() }
        if session?.phase == .holding, !gpsSuspended, Date().timeIntervalSince(lastRecoveryAttempt) >= 20 {
            session?.retryRecovery(); recover()
        }
    }
    private func suspendGPS() {
        guard !gpsSuspended else { return }
        gpsSuspended = true; muteGuidance(); record("gps_unreliable")
        status = simulated ? "SIMULATION · location updates paused. Waiting for a fresh simulated position." : "GPS unreliable · guidance paused. Continue safely and follow road signs."
    }
    private func muteGuidance() {
        instruction = "Continue safely and follow road signs"
        distanceToTurn = ""
        provider?.routeVoiceController.speechSynthesizer.muted = true
        provider?.routeVoiceController.speechSynthesizer.interruptSpeaking()
    }
    private func recover() {
        recoveryTask?.cancel()
        lastRecoveryAttempt = Date()
        guard let provider, session?.phase == .planning else { return }
        status = "Finding a connection to the remaining original route…"
        let targets = session!.recoveryTargets()
        let requestGeneration = generation
        recoveryTask = Task { [weak self] in
            guard let self else { return }
            for target in targets {
                guard !Task.isCancelled, self.generation == requestGeneration, self.driving,
                      let location = self.latest, self.qualityFix(location).usable(now: Date().timeIntervalSince1970) else { break }
                var origin = Waypoint(coordinate: location.coordinate)
                if location.course >= 0 && location.speed >= 2 { origin.heading = location.course; origin.headingAccuracy = 45 }
                var destination = Waypoint(coordinate: target.point.coordinate, name: "Rejoin practice route")
                destination.heading = target.heading; destination.headingAccuracy = 40
                let options = self.routeOptions([origin, destination])
                options.initialManeuverAvoidanceRadius = max(80, max(0, location.speed) * 8)
                let result = await provider.mapboxNavigation.routingProvider().calculateRoutes(options: options).result
                guard !Task.isCancelled, self.generation == requestGeneration, self.driving else { return }
                guard case .success(let routes) = result, let current = self.latest else { continue }
                let route = routes.mainRoute.route
                let points = route.shape?.coordinates.map(\.point) ?? []
                let uturn = route.legs.flatMap(\.steps).contains { $0.maneuverDirection == .uTurn }
                if self.session?.acceptConnector(Path(points), target: target, from: self.qualityFix(current),
                    now: Date().timeIntervalSince1970, duration: route.expectedTravelTime, containsUTurn: uturn) == true {
                    self.announcements.stopSpeaking(at: .immediate)
                    provider.mapboxNavigation.tripSession().startActiveGuidance(with: routes, startLegIndex: 0)
                    provider.routeVoiceController.speechSynthesizer.muted = self.gpsSuspended
                    self.record("connector_accepted_to_\(target.leg)"); self.updateStatus(); return
                }
            }
            guard !Task.isCancelled, self.generation == requestGeneration, self.driving else { return }
            self.session?.hold()
            provider.mapboxNavigation.tripSession().setToIdle()
            self.status = "No suitable connection found. Follow road signs; guidance is paused."
            self.record("recovery_unavailable")
        }
    }

    func stop() {
        guard driving else { return }
        let completed = session?.phase == .finished
        if !completed { record("stopped"); saveEvidence() }
        session?.stop(); recoveryTask?.cancel(); recoveryTask = nil; generation = UUID()
        subscriptions.removeAll(); timer?.invalidate(); timer = nil
        muteGuidance(); provider?.mapboxNavigation.tripSession().setToIdle()
        locationManager.stopUpdatingLocation(); announcements.stopSpeaking(at: .immediate)
        driving = false; ready = false
        status = completed ? "Practice route complete. You can share the event report below." : "Test ended. You can share the event report below."
    }
    private func updateStatus() {
        guard let session else { return }
        switch session.phase {
        case .following: status = "Original route · section \(session.leg + 1) of \(session.original.count) · \(session.skipped.count) reconnections"
        case .connecting(let target): status = "Reconnecting ahead · original section \(target.leg + 1)"
        case .finished: status = "Route finished · \(session.visitedLegs.count) sections driven · \(session.skipped.count) skipped ranges"
        default: break
        }
        if simulated { status = "SIMULATION · " + status }
    }
    private func announce(_ text: String) {
        guard !gpsSuspended else { return }
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? AVAudioSession.sharedInstance().setActive(true)
        let speech = AVSpeechUtterance(string: text); speech.voice = AVSpeechSynthesisVoice(language: "en-GB")
        announcements.speak(speech)
    }
    private func record(_ event: String) {
        events.append(.init(seconds: Int(Date().timeIntervalSince(startedAt)), event: event, leg: session?.leg ?? 0))
    }
    private func saveEvidence() {
        guard let session else { return }
        let report = TestEvidence(simulated: simulated, endedAt: Date(), completedLegs: session.visitedLegs.sorted(), skipped: session.skipped, events: events)
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("Routes-pilot-\(UUID().uuidString).json")
        do { try JSONEncoder().encode(report).write(to: url, options: .atomic); evidenceURL = url }
        catch { status = "Test ended, but the event report could not be saved." }
    }
    private func path(_ leg: RouteLeg) -> Path {
        var points: [RouteCore.Point] = []
        for step in leg.steps {
            for point in step.shape?.coordinates.map(\.point) ?? [] {
                if points.last != point { points.append(point) }
            }
        }
        return Path(points)
    }
}

extension CLLocationCoordinate2D { var point: RouteCore.Point { RouteCore.Point(latitude, longitude) } }
extension RouteCore.Point { var coordinate: CLLocationCoordinate2D { .init(latitude: latitude, longitude: longitude) } }
extension CLLocation {
    var fix: Fix { Fix(point: coordinate.point, time: timestamp.timeIntervalSince1970, accuracy: horizontalAccuracy,
                       course: course >= 0 ? course : nil, speed: max(0, speed)) }
}
