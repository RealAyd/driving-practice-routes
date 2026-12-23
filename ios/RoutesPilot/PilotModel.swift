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
    /// Written by the route generator: the restrictions the route was checked with.
    let vehicle: VehicleProfile?
    static func load(resource: String = "brentwood-pilot") throws -> RouteSeed {
        guard let url = Bundle.main.url(forResource: resource, withExtension: "json") else { throw PilotError.route }
        return try JSONDecoder().decode(Self.self, from: Data(contentsOf: url))
    }
}
enum PilotError: Error { case route }
struct TestEvent: Codable { let seconds: Int; let event: String; let leg: Int }
/// What the app tried to say during a rehearsal and whether it was heard in full.
struct SpokenRecord: Codable { let seconds: Int; let text: String; let priority: Bool; var outcome: String }
// Synthetic rehearsal only. Never capture or export a person's live GPS trail.
struct ReplayMatchSnapshot: Codable {
    let seconds: Int
    let traceStage: String
    let latitude: Double
    let longitude: Double
    let drivenMetres: Int
    let activeLeg: Int
    let activeLegProgressMetres: Int
    let globalSeparationMetres: Int
    let activeLegSeparationMetres: Int
    let windowSeparationMetres: Int
    let windowStartMetres: Int
    let windowEndMetres: Int
    let headingDifferenceDegrees: Int?
    let sdkOffRoute: Bool
    let syntheticOffRoute: Bool
    var coreEvent: String
}
// Geometry the CI validator uses to recompute route separation itself rather
// than trusting the app's own departure and rejoin conclusions.
struct ConnectorEvidence: Codable {
    let targetLeg: Int
    let roads: [String]
    let instructions: [String]
    let lengthMetres: Int
    let points: [[Double]]
    /// Where the moving car was on the connector when it was accepted.
    let startAlongMetres: Int
    let retracedMetres: Int
    let score: Int
}
/// One connector Mapbox offered during a recovery attempt, and why it was or
/// was not used. Geometry is kept only for the synthetic rehearsal.
struct ConnectorCandidate: Codable {
    let seconds: Int
    let targetLeg: Int
    let roads: [String]
    let lengthMetres: Int
    let durationSeconds: Int
    let retracedMetres: Int?
    let reversedPracticeMetres: Int?
    let skippedPracticeMetres: Int?
    let score: Int?
    var outcome: String
    let points: [[Double]]?
}
/// Shareable report for supervised road tests. It records what the app decided
/// and said, never the device's GPS trail or the Mapbox token.
struct TestEvidence: Codable {
    let pilot = "brentwood-warley-eagle-v1"
    let appVersion: String
    let appBuild: String
    let routeId: String?
    let simulated: Bool
    let missedTurnRehearsal: Bool
    let endedAt: Date
    let completedLegs: [Int]
    let skipped: [SkippedSection]
    let events: [TestEvent]
    let speech: [SpokenRecord]
    let connectorCandidates: [ConnectorCandidate]
}

@MainActor
final class PilotModel: NSObject, ObservableObject, CLLocationManagerDelegate, AVSpeechSynthesizerDelegate {
    @Published var status = "Start with a simulated drive, then test the same build on your iPhone."
    @Published var preparing = false
    @Published var ready = false
    @Published var driving = false
    @Published var evidenceURL: URL?
    @Published var instruction = "Follow the practice route"
    @Published var distanceToTurn = ""
    @Published var canInjectMissedTurn = false
    /// The catalogue route being prepared or driven.
    @Published private(set) var currentRoute: CatalogueRoute?
    /// Restrictions for every Mapbox request on the current route: the route,
    /// the approach to its start and missed-turn connectors.
    private(set) var vehicle = VehicleProfile.car
    @Published private(set) var routeLengthMetres: Double?
    @Published private(set) var routeDurationSeconds: Double?
    @Published private(set) var speedLimitText: String?
    @Published private(set) var overSpeedLimit = false
    /// Live GPS practice outcomes: route id, finished, skipped sections.
    var onPracticeLogged: ((String, Bool, Int) -> Void)?
    private var speedWatch = SpeedWatch()
    private var practiceBegan = false
    private var voiceOff: Bool { !NavigationPreferences.current.voice }
    /// Mapbox's own voice stays muted; the app speaks its filtered instructions.
    private var guidanceMuted = true
    /// Arrival sentences are silent at internal checkpoints of the practice
    /// route, and on a connector, where "You're back on your practice route"
    /// replaces the SDK's premature "You have arrived" about 70 yards early.
    private var atIntermediateLeg: Bool {
        guard !approaching, let session else { return false }
        switch session.phase {
        case .following: return session.leg < session.original.count - 1
        case .connecting: return true
        default: return false
        }
    }
    private(set) var provider: MapboxNavigationProvider?
    private(set) var originalRoutes: NavigationRoutes?
    private(set) var session: PracticeSession?
    private let locationManager = CLLocationManager()
    private var latest: CLLocation?
    private var simulated = true
    private var rehearsal = false
    var rehearsalIsActive: Bool { rehearsal }
    var isLiveMode: Bool { !simulated }
    @Published private(set) var approaching = false
    private let traceLocations = PassthroughSubject<CLLocation, Never>()
    private var traceTimer: Timer?
    private enum TraceState { case approach, original, wrongTurn, connector, remaining, holding, failed }
    // Synthetic rehearsal origin on Brook Street (A1023), about 1.9 km west of
    // the start, so the rehearsal also proves guidance to the start.
    private let rehearsalOrigin = RouteCore.Point(51.610926, 0.2713573)
    private var approach: StartApproach?
    private var approachNeedsRoute = false
    private var approachTask: Task<Void, Never>?
    private var lastApproachRequest = Date.distantPast
    private var approachPath: Path?
    private var approachInstructions: [String] = []
    private var approachTrace: Path?
    private var wrongTurnPath: Path?
    private var wrongTurnJunctionAlong: Double?
    private var enteredWrongRoad = false
    private var maxOriginalSeparation = 0.0
    private var maximumActiveLegSeparation = 0.0
    private var maximumHeadingDifference = 0.0
    private var replaySnapshots: [ReplayMatchSnapshot] = []
    private var connectorEvidence: ConnectorEvidence?
    private var check = RecoveryCheck()
    @Published var recoveryMilestones = "Deviation · Connector · Rejoined · Completed"
    private var automationEnabled: Bool { ProcessInfo.processInfo.arguments.contains("--recovery-check") }
    private var traceState: TraceState = .original
    private var traceAlong = 0.0
    private var deviationOrigin: RouteCore.Point?
    private var deviationBearing = 0.0
    private var subscriptions: Set<AnyCancellable> = []
    private var recoveryTask: Task<Void, Never>?
    private var timer: Timer?
    private var events: [TestEvent] = []
    private var startedAt = Date()
    private var gpsSuspended = false
    private var sdkOffRoute = false
    private let announcements = AVSpeechSynthesizer()
    /// Safety messages (missed turn, back on route, start reached) that
    /// directions must queue behind rather than interrupt.
    private var priorityUtterances: Set<ObjectIdentifier> = []
    private var spokenIndex: [ObjectIdentifier: Int] = [:]
    private var spokenLog: [SpokenRecord] = []
    private var connectorLog: [ConnectorCandidate] = []
    private var generation = UUID()
    private var lastRecoveryAttempt = Date.distantPast

    override init() {
        super.init()
        announcements.delegate = self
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
        traceTimer?.invalidate(); traceTimer = nil
        wrongTurnPath = nil; wrongTurnJunctionAlong = nil; enteredWrongRoad = false
        maxOriginalSeparation = 0; maximumActiveLegSeparation = 0
        maximumHeadingDifference = 0; replaySnapshots = []; connectorEvidence = nil
        resetApproach(); approachPath = nil; approachTrace = nil; approachInstructions = []
        canInjectMissedTurn = false
        latest = nil
    }

    func prepare(token input: String, simulated: Bool, rehearsal: Bool = false, route: CatalogueRoute? = nil) async {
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
        // The synthetic missed turn is mapped for the Warley Hill route only.
        self.rehearsal = rehearsal && simulated && (route?.rehearsal ?? true)
        currentRoute = route; routeLengthMetres = nil; routeDurationSeconds = nil
        let requestGeneration = generation
        status = "Requesting the draft route from Mapbox…"
        do {
            let seed = try RouteSeed.load(resource: route?.resource ?? "brentwood-pilot")
            let profile = seed.vehicle ?? .car
            guard profile.isValid else { status = "This route's vehicle settings are not usable. No drive has started."; return }
            vehicle = profile
            MapboxOptions.accessToken = token
            // Local speech keeps the pilot independent of a cloud voice request.
            let routing = RoutingConfig(datasetProfileIdentifier: .automobile,
                alternativeRoutesDetectionConfig: nil, fasterRouteDetectionConfig: nil,
                rerouteConfig: .init(detectsReroute: false), routeRefreshPeriod: nil,
                routingProviderSource: .online, prefersOnlineRoute: false)
            let config = CoreConfig(credentials: .init(accessToken: token), routingConfig: routing,
                locationSource: self.rehearsal ? .custom(LocationClient(
                    locations: traceLocations.eraseToAnyPublisher(),
                    headings: Empty<CLHeading, Never>(completeImmediately: false).eraseToAnyPublisher(),
                    startUpdatingLocation: {}, stopUpdatingLocation: {},
                    startUpdatingHeading: {}, stopUpdatingHeading: {}))
                    : simulated ? .simulation(initialLocation: CLLocation(latitude: seed.checkpoints[0].point.latitude, longitude: seed.checkpoints[0].point.longitude)) : .live,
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
            if self.rehearsal {
                // Request a legal-road departure to Woodman Road. Do not synthesize
                // arbitrary sideways movement outside the mapped carriageway.
                let wrongEnd = CLLocationCoordinate2D(latitude: 51.608063, longitude: 0.301376)
                // Constrain departure heading to the original forward carriageway.
                // Otherwise Mapbox may legitimately route the synthetic trip in the
                // opposite direction on Warley Hill before reaching Woodman Road.
                var startWaypoint = Waypoint(coordinate: seed.checkpoints[0].point.coordinate)
                startWaypoint.heading = seed.checkpoints[0].heading
                startWaypoint.headingAccuracy = 30
                let waypoints = [startWaypoint, Waypoint(coordinate: wrongEnd)]
                let wrongResult = await provider.mapboxNavigation.routingProvider()
                    .calculateRoutes(options: routeOptions(waypoints)).result
                guard requestGeneration == generation else { return }
                guard case .success(let wrongRoutes) = wrongResult else {
                    status = "Mapped Woodman Road departure unavailable; no recovery test started."; return
                }
                let departure = Path(wrongRoutes.mainRoute.route.shape?.coordinates.map(\.point) ?? [])
                guard departure.length > 120,
                      (departure.points.last?.distance(to: RouteCore.Point(wrongEnd.latitude, wrongEnd.longitude)) ?? .infinity) < 25,
                      (departure.points.first?.distance(to: legs[0].points[0]) ?? .infinity) < 30,
                      departure.points.contains(where: { (legs[0].project($0)?.distance ?? 0) > 45 }) else {
                    status = "The mapped departure did not leave the route; no recovery test started."; return
                }
                // Require the mapped path to pass the actual Warley Hill/Woodman
                // junction, then retain enough road beyond it for a real departure.
                let junction = RouteCore.Point(51.607620, 0.297667)
                guard let turn = departure.project(junction), turn.distance <= 10,
                      departure.length - turn.along >= 100 else {
                    status = "The departure does not pass the Woodman Road junction."; return
                }
                wrongTurnPath = departure
                wrongTurnJunctionAlong = turn.along
            }
            originalRoutes = routes
            routeLengthMetres = routes.mainRoute.route.distance
            routeDurationSeconds = routes.mainRoute.route.expectedTravelTime
            ready = true
            status = String(format: "Draft route ready · %.1f miles · %d sections. Review the preview before starting.", session!.total / 1609.344, legs.count)
        } catch { status = "The route geometry could not be validated. No drive has started." }
    }

    private func routeOptions(_ waypoints: [Waypoint]) -> NavigationRouteOptions {
        let options = NavigationRouteOptions(waypoints: waypoints, profileIdentifier: .automobile)
        options.waypoints = options.waypoints.map { var w = $0; w.coordinateAccuracy = 20; return w }
        options.locale = Locale(identifier: "en_GB")
        options.unitMeasurementSystem = NavigationPreferences.current.units == .kilometres ? .metric : .imperial
        options.includesAlternativeRoutes = false
        options.refreshingEnabled = false
        options.allowsUTurnAtWaypoint = false
        // Learner cars and motorcycles may not use motorways; a test lorry may,
        // but only on roads that take its height, width and weight.
        options.roadClassesToAvoid = vehicle.avoidsMotorways ? [.motorway, .ferry, .toll] : [.ferry, .toll]
        options.maximumHeight = vehicle.maxHeightMetres.map { Measurement(value: $0, unit: UnitLength.meters) }
        options.maximumWidth = vehicle.maxWidthMetres.map { Measurement(value: $0, unit: UnitLength.meters) }
        options.maximumWeight = vehicle.maxWeightTonnes.map { Measurement(value: $0, unit: UnitMass.metricTons) }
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
                status = "Waiting for an iPhone GPS fix. Stay parked safely."; return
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
                  latest.coordinate.point.distance(to: start) <= StartApproach.maximumApproachMetres else {
                status = "You are too far from Brentwood to be guided to this route's start. Move closer and try again."; return
            }
        }
        // Away from the start, guide there first; the approach is never practice.
        let needsApproach = rehearsal || (!simulated && latest.map {
            StartApproach(firstLeg: session!.original[0]).needsApproach(from: $0.fix)
        } == true)
        startedAt = Date(); events = []; evidenceURL = nil; gpsSuspended = false
        traceState = rehearsal ? .approach : .original; traceAlong = 0; deviationOrigin = nil; canInjectMissedTurn = false
        check = RecoveryCheck(); enteredWrongRoad = false; maxOriginalSeparation = 0
        maximumActiveLegSeparation = 0; maximumHeadingDifference = 0; replaySnapshots = []
        connectorEvidence = nil; resetApproach(); approachPath = nil; approachTrace = nil; approachInstructions = []
        spokenLog = []; spokenIndex = [:]; priorityUtterances = []; connectorLog = []
        updateMilestoneDisplay()
        record("started"); driving = true; sdkOffRoute = false
        practiceBegan = false; speedWatch = SpeedWatch(); speedLimitText = nil; overSpeedLimit = false
        let navigation = provider!.mapboxNavigation
        navigation.tripSession().session.receive(on: DispatchQueue.main).sink { [weak self] session in
            self?.sdkOffRoute = session.state == .activeGuidance(.offRoute)
        }.store(in: &subscriptions)
        // Show the SDK's visual banner (the next manoeuvre) and speak its voice
        // instructions, both without arrivals at internal checkpoints.
        provider!.routeVoiceController.speechSynthesizer.muted = true
        navigation.navigation().bannerInstructions.receive(on: DispatchQueue.main).sink { [weak self] state in
            guard let self, !self.gpsSuspended, self.session?.phase != .planning, self.session?.phase != .holding, self.session?.phase != .finished,
                  let text = GuidanceText.practice(state.visualInstruction.primaryInstruction.text ?? "",
                                                   intermediateArrival: self.atIntermediateLeg) else { return }
            self.instruction = text
        }.store(in: &subscriptions)
        navigation.navigation().voiceInstructions.receive(on: DispatchQueue.main).sink { [weak self] state in
            guard let self, !self.guidanceMuted, !self.gpsSuspended, self.session?.phase != .planning,
                  self.session?.phase != .holding, self.session?.phase != .finished,
                  let text = GuidanceText.practice(state.spokenInstruction.text, intermediateArrival: self.atIntermediateLeg) else { return }
            self.speakGuidance(text)
        }.store(in: &subscriptions)
        navigation.navigation().locationMatching.receive(on: DispatchQueue.main).sink { [weak self] state in
            self?.updateSpeedLimit(state)
        }.store(in: &subscriptions)
        navigation.navigation().routeProgress.receive(on: DispatchQueue.main).sink { [weak self] state in
            guard let self, !self.gpsSuspended, self.session?.phase != .planning, self.session?.phase != .holding, self.session?.phase != .finished else { return }
            guard let remaining = state?.routeProgress.currentLegProgress.currentStepProgress.distanceRemaining else { return }
            self.distanceToTurn = NavigationPreferences.current.units.turnDistance(remaining)
        }.store(in: &subscriptions)
        guidanceMuted = voiceOff
        if needsApproach { beginApproach() } else { beginPractice() }
        if rehearsal {
            traceLocations.receive(on: DispatchQueue.main).sink { [weak self] location in self?.receive(location) }
                .store(in: &subscriptions)
            traceTimer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in
                Task { @MainActor in self?.emitTrace() }
            }
            emitTrace()
        } else if simulated {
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
        // Prove road entry independently of SDK off-route: beyond the mapped
        // junction, on the departure geometry, and outside the core's 30 m corridor.
        // Recovery may correctly trigger before 60 m separation; do not delay it
        // merely to reach an arbitrary distance from the road's far endpoint.
        let separation = session?.original.map {
            $0.project(f.point)?.distance ?? .infinity
        }.min() ?? 0
        if rehearsal, case .wrongTurn = traceState {
            maxOriginalSeparation = max(maxOriginalSeparation, separation.isFinite ? separation : 0)
            let departurePosition = wrongTurnPath?.project(f.point)
            let onWoodman = wrongTurnJunctionAlong.map { junctionAlong in
                departurePosition.map { $0.distance <= 5 && $0.along >= junctionAlong + 30 } ?? false
            } ?? false
            if !enteredWrongRoad && separation > 30 && onWoodman {
                enteredWrongRoad = true
                record("mapped_wrong_turn_entered")
            }
        }
        let confirmedSyntheticDeparture = rehearsal && traceState == .wrongTurn && enteredWrongRoad && separation >= 35
        if rehearsal, let active = session?.original[session?.leg ?? 0] {
            let activeDistance = active.project(f.point)?.distance ?? .infinity
            maximumActiveLegSeparation = max(maximumActiveLegSeparation, activeDistance.isFinite ? activeDistance : 0)
            let along = session?.along ?? 0
            // Mirror the core's actual permitted progress projection to
            // distinguish wrong-leg, window, and bearing rejections.
            let windowStart = max(0, along - 35)
            let windowEnd = min(active.length, along + 90)
            let windowProjection = active.project(f.point, window: windowStart...windowEnd)
            let windowDistance = windowProjection?.distance ?? .infinity
            let headingError = f.course.flatMap { course in
                windowProjection.map { angleDifference(course, $0.bearing) }
            }
            if let headingError { maximumHeadingDifference = max(maximumHeadingDifference, headingError) }
            let stage: String
            switch traceState {
            case .approach: stage = "approach"
            case .wrongTurn: stage = "wrong_turn"
            case .original: stage = "original"
            case .remaining: stage = "remaining"
            case .connector: stage = "connector"
            case .holding: stage = "holding"
            case .failed: stage = "failed"
            }
            let toInt: (Double) -> Int = { $0.isFinite ? Int($0.rounded()) : -1 }
            let snapshot = ReplayMatchSnapshot(
                seconds: Int(Date().timeIntervalSince(startedAt)),
                traceStage: stage,
                latitude: f.point.latitude, longitude: f.point.longitude,
                drivenMetres: toInt(traceAlong), activeLeg: session?.leg ?? 0,
                activeLegProgressMetres: toInt(along),
                globalSeparationMetres: toInt(separation),
                activeLegSeparationMetres: toInt(activeDistance),
                windowSeparationMetres: toInt(windowDistance),
                windowStartMetres: toInt(windowStart),
                windowEndMetres: toInt(windowEnd),
                headingDifferenceDegrees: headingError.map(toInt),
                sdkOffRoute: sdkOffRoute, syntheticOffRoute: confirmedSyntheticDeparture,
                coreEvent: "pending")
            replaySnapshots.append(snapshot)
            // Retain the entire rehearsal (bounded by its 720 s timeout) so the
            // departure, deviation, connector and rejoin samples remain auditable.
            if replaySnapshots.count > 1_200 { replaySnapshots.removeFirst() }
        }
        if approaching { receiveApproach(f, now: now); return }
        // The rehearsal feeds Mapbox's own off-route state, exactly as live GPS
        // does. The harness's departure proof is telemetry only and never drives
        // the recovery state machine.
        let event = session?.update(f, now: now, offRoute: sdkOffRoute) ?? .none
        if rehearsal, !replaySnapshots.isEmpty {
            replaySnapshots[replaySnapshots.count - 1].coreEvent = String(describing: event)
            writeAutomationReport()
        }
        if event == .poorGPS { suspendGPS(); return }
        if gpsSuspended, f.usable(now: now) {
            gpsSuspended = false; record("gps_recovered")
            guidanceMuted = voiceOff || (session?.phase == .planning || session?.phase == .holding)
            updateStatus()
        }
        switch event {
        case .needsRecovery:
            if rehearsal && !enteredWrongRoad { failReplay("premature_deviation_before_wrong_road"); return }
            canInjectMissedTurn = false
            if rehearsal {
                // Keep driving along the wrong road while Mapbox calculates, as
                // a real car does; the connector must be accepted from wherever
                // the car has reached by then.
                guard mark(.deviationConfirmed) else { return }
            }
            record("deviation_confirmed")
            muteGuidance()
            announce("You've missed a turn. Finding a way back to your practice route.", priority: true)
            recover()
        case .rejoined(let leg):
            if priorityUtterances.isEmpty { announcements.stopSpeaking(at: .immediate) }
            announce("You're back on your practice route.", priority: true)
            recoveryTask?.cancel(); recoveryTask = nil
            guard let originalRoutes else { return }
            // Off-route state belonged to the connector; wait for the SDK to
            // report on the original route before it counts again.
            sdkOffRoute = false
            provider?.mapboxNavigation.tripSession().startActiveGuidance(with: originalRoutes, startLegIndex: leg)
            guidanceMuted = voiceOff
            if rehearsal {
                traceState = .remaining; traceAlong = session?.along ?? 0
                guard mark(.originalRejoined) else { return }
            }
            instruction = "Back on your practice route"
            distanceToTurn = ""
            record("rejoined_original"); updateStatus()
        case .legAdvanced(let leg):
            provider?.mapboxNavigation.navigation().switchLeg(newLegIndex: leg)
            // The departure is one continuous path spanning several original legs.
            // Only leg-local replay paths restart when the original leg advances.
            if rehearsal && (traceState == .original || traceState == .remaining) {
                traceAlong = 0
            }
            record("checkpoint_passed"); updateStatus()
        case .finished:
            if rehearsal { guard mark(.remainderCompleted) else { return } }
            record("finished")
            if !simulated, let id = currentRoute?.id { onPracticeLogged?(id, true, session?.skipped.count ?? 0) }
            guidanceMuted = true
            announcements.stopSpeaking(at: .immediate)
            instruction = "Practice route complete"
            distanceToTurn = ""
            announce("Practice route complete. Stop only where it is safe and legal.", priority: true)
            provider?.mapboxNavigation.tripSession().setToIdle()
            updateStatus(); saveEvidence()
        default: break
        }
    }

    // The rehearsal uses synthetic positions through Mapbox's custom location
    // source and the same session/recovery path as live GPS. It is never a
    // substitute for checking road geometry and speech in a real drive.
    private func emitTrace() {
        guard driving, rehearsal, let session else { return }
        let path: Path
        let point: RouteCore.Point
        let course: Double
        let speed: Double
        switch traceState {
        case .approach:
            // Parked at the origin until Mapbox supplies the approach, then drive
            // it and continue through the start as a real car would.
            if let approachTrace {
                path = approachTrace
                traceAlong = min(path.length, traceAlong + 14)
                (point, course) = tracePosition(path, along: traceAlong)
                speed = traceAlong >= path.length ? 0 : 14
            } else {
                point = rehearsalOrigin; course = 0; speed = 0
            }
        case .original, .remaining:
            guard session.phase == .following, session.leg < session.original.count else { return }
            path = session.original[session.leg]
            traceAlong = min(path.length, traceAlong + 8)
            (point, course) = tracePosition(path, along: traceAlong)
            speed = traceAlong >= path.length ? 0 : 8
        case .wrongTurn:
            guard let departure = wrongTurnPath else { failReplay("missing_mapped_wrong_turn"); return }
            path = departure
            traceAlong = min(path.length, traceAlong + 12)
            (point, course) = tracePosition(path, along: traceAlong)
            speed = traceAlong >= path.length ? 0 : 12
        case .connector:
            guard case .connecting = session.phase, let connector = session.connector else { return }
            path = connector
            traceAlong = min(path.length, traceAlong + 8)
            (point, course) = tracePosition(path, along: traceAlong)
            speed = traceAlong >= path.length ? 0 : 8
        case .holding:
            guard let latest else { return }
            point = latest.coordinate.point
            course = latest.course >= 0 ? latest.course : 0
            speed = 0
        case .failed:
            return
        }
        // Fresh timestamps permit the real recovery state machine to confirm
        // deviation over time. No device location is used or stored here.
        let fix = CLLocation(coordinate: point.coordinate, altitude: 0,
            horizontalAccuracy: 5, verticalAccuracy: 5, course: course,
            speed: speed, timestamp: Date())
        traceLocations.send(fix)
    }

    private func tracePosition(_ path: Path, along: Double) -> (RouteCore.Point, Double) {
        let d = min(path.length, max(0, along))
        guard path.points.count > 1 else { return (path.points[0], 0) }
        let i = (0..<(path.points.count - 1)).first(where: { path.offsets[$0 + 1] >= d })
            ?? path.points.count - 2
        let a = path.points[i], b = path.points[i + 1]
        let span = max(0.001, path.offsets[i + 1] - path.offsets[i])
        let t = min(1, max(0, (d - path.offsets[i]) / span))
        return (RouteCore.Point(a.latitude + (b.latitude - a.latitude) * t,
                                a.longitude + (b.longitude - a.longitude) * t), a.bearing(to: b))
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
        if rehearsal && Date().timeIntervalSince(startedAt) > 900 {
            failReplay("replay_timeout"); return
        }
        if latest.map({ !qualityFix($0).usable(now: Date().timeIntervalSince1970) }) ?? true { suspendGPS() }
        if approaching, approachNeedsRoute, !gpsSuspended { requestApproachRoute() }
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
        guidanceMuted = true
        announcements.stopSpeaking(at: .immediate)
    }
    /// Asks Mapbox for a connector to each eligible forward checkpoint at once,
    /// then chooses the best for a learner rather than the first legal one.
    /// Each request yields one route only: alternatives are not requested,
    /// because the SDK may switch guidance to an alternative by itself
    /// (MapboxNavigator.rerouteControllerWantsSwitchToAlternative is not gated
    /// by detectsReroute) while the practice session tracks a different path.
    private func recover() {
        recoveryTask?.cancel()
        lastRecoveryAttempt = Date()
        guard let provider, session?.phase == .planning else { return }
        status = "Finding a connection to the remaining original route…"
        let targets = session!.recoveryTargets()
        let requestGeneration = generation
        recoveryTask = Task { [weak self] in
            guard let self else { return }
            var chosen: (assessment: ConnectorAssessment, routes: NavigationRoutes, index: Int)?
            if let location = self.latest, self.qualityFix(location).usable(now: Date().timeIntervalSince1970), !targets.isEmpty {
                var origin = Waypoint(coordinate: location.coordinate)
                if location.course >= 0 && location.speed >= 2 { origin.heading = location.course; origin.headingAccuracy = 45 }
                let routing = provider.mapboxNavigation.routingProvider()
                // One request at a time. Three concurrent requests (run 47410270669)
                // left recovery waiting indefinitely with no response or failure.
                var responses: [(RecoveryTarget, NavigationRoutes?, timedOut: Bool)] = []
                for target in targets {
                    // Mapbox speaks "You have arrived at <name>" shortly before the rejoin point.
                    var destination = Waypoint(coordinate: target.point.coordinate, name: "your practice route")
                    destination.heading = target.heading; destination.headingAccuracy = 40
                    let options = self.routeOptions([origin, destination])
                    options.initialManeuverAvoidanceRadius = max(80, max(0, location.speed) * 8)
                    let outcome = await Self.routes(routing.calculateRoutes(options: options), timeout: Self.connectorRequestTimeout)
                    guard !Task.isCancelled, self.generation == requestGeneration, self.driving else { return }
                    responses.append((target, outcome.routes, outcome.timedOut))
                }
                // The rehearsal reproduces mobile-network latency: CI responses
                // arrive within a second, so without this the synthetic car never
                // moves between request and decision (run 47413970392). After 3 s
                // at 12 m/s it is about 36 m on, beyond the old 30 m limit.
                if self.rehearsal {
                    try? await Task.sleep(nanoseconds: Self.rehearsalNetworkDelay)
                    guard !Task.isCancelled, self.generation == requestGeneration, self.driving else { return }
                }
                // Judge every connector against where the car is now, after the
                // last response, not where it was when the requests were sent.
                if let current = self.latest {
                    let fix = self.qualityFix(current), now = Date().timeIntervalSince1970
                    let seconds = Int(Date().timeIntervalSince(self.startedAt))
                    for (target, routes, timedOut) in responses {
                        guard let routes else {
                            self.connectorLog.append(ConnectorCandidate(seconds: seconds, targetLeg: target.leg, roads: [],
                                lengthMetres: 0, durationSeconds: 0, retracedMetres: nil, reversedPracticeMetres: nil,
                                skippedPracticeMetres: nil, score: nil, outcome: timedOut ? "request_timed_out" : "request_failed", points: nil))
                            continue
                        }
                        let route = routes.mainRoute.route
                        let path = Path(route.shape?.coordinates.map(\.point) ?? [])
                        let uturn = route.legs.flatMap(\.steps).contains { $0.maneuverDirection == .uTurn }
                        let assessment = self.session?.assessConnector(path, target: target, from: fix, now: now,
                            duration: route.expectedTravelTime, containsUTurn: uturn)
                        self.connectorLog.append(ConnectorCandidate(seconds: seconds, targetLeg: target.leg,
                            roads: Self.roads(route), lengthMetres: Int(path.length.rounded()),
                            durationSeconds: Int(route.expectedTravelTime.rounded()),
                            retracedMetres: assessment.map { Int($0.retracedMetres.rounded()) },
                            reversedPracticeMetres: assessment.map { Int($0.reversedPracticeMetres.rounded()) },
                            skippedPracticeMetres: assessment.map { Int($0.skippedPracticeMetres.rounded()) },
                            score: assessment.map { Int($0.score.rounded()) },
                            outcome: assessment == nil ? (uturn ? "rejected_u_turn" : "rejected") : "ranked_lower",
                            points: self.rehearsal ? path.points.map { [$0.latitude, $0.longitude] } : nil))
                        if let assessment, chosen == nil || assessment.score < chosen!.assessment.score {
                            chosen = (assessment, routes, self.connectorLog.count - 1)
                        }
                    }
                }
            }
            guard !Task.isCancelled, self.generation == requestGeneration, self.driving else { return }
            if let chosen, let current = self.latest {
                let route = chosen.routes.mainRoute.route
                let points = route.shape?.coordinates.map(\.point) ?? []
                let target = chosen.assessment.target
                if self.session?.acceptConnector(Path(points), target: target, from: self.qualityFix(current),
                    now: Date().timeIntervalSince1970, duration: route.expectedTravelTime, containsUTurn: false) == true {
                    self.connectorLog[chosen.index].outcome = "chosen"
                    self.sdkOffRoute = false
                    provider.mapboxNavigation.tripSession().startActiveGuidance(with: chosen.routes, startLegIndex: 0)
                    self.guidanceMuted = self.voiceOff || self.gpsSuspended
                    if self.rehearsal {
                        self.connectorEvidence = ConnectorEvidence(targetLeg: target.leg, roads: Self.roads(route),
                            instructions: route.legs.flatMap(\.steps).map(\.instructions),
                            lengthMetres: Int(Path(points).length.rounded()),
                            points: points.map { [$0.latitude, $0.longitude] },
                            startAlongMetres: Int((self.session?.connectorAlong ?? 0).rounded()),
                            retracedMetres: Int(chosen.assessment.retracedMetres.rounded()),
                            score: Int(chosen.assessment.score.rounded()))
                        guard self.mark(.connectorAccepted) else { return }
                        self.traceState = .connector; self.traceAlong = self.session?.connectorAlong ?? 0
                    }
                    self.record("connector_accepted_to_\(target.leg)"); self.updateStatus(); return
                }
            }
            self.session?.hold()
            if self.rehearsal { self.traceState = .holding }
            provider.mapboxNavigation.tripSession().setToIdle()
            self.status = "No suitable connection found. Follow road signs; guidance is paused."
            self.record("recovery_unavailable")
            if self.rehearsal { self.failReplay("no_acceptable_mapbox_connector") }
        }
    }
    /// A connector request that never answers must not leave recovery waiting
    /// with guidance muted. The SDK awaits the native router's callback with no
    /// timeout, and cancelling its task does not end that wait, so the timeout
    /// races the request instead of relying on cancellation.
    static let connectorRequestTimeout: TimeInterval = 12
    static let rehearsalNetworkDelay: UInt64 = 3_000_000_000
    private static func routes(_ fetch: Task<NavigationRoutes, Error>, timeout: TimeInterval) async -> (routes: NavigationRoutes?, timedOut: Bool) {
        let once = ResumeOnce()
        return await withCheckedContinuation { (continuation: CheckedContinuation<(routes: NavigationRoutes?, timedOut: Bool), Never>) in
            Task {
                let routes = try? await fetch.value
                if once.claim() { continuation.resume(returning: (routes, false)) }
            }
            Task {
                try? await Task.sleep(nanoseconds: UInt64(timeout * 1_000_000_000))
                if once.claim() { fetch.cancel(); continuation.resume(returning: (nil, true)) }
            }
        }
    }
    private static func roads(_ route: MapboxDirections.Route) -> [String] {
        var roads: [String] = []
        for name in route.legs.flatMap(\.steps).compactMap({ $0.names?.first }) where roads.last != name { roads.append(name) }
        return roads
    }

    private func resetApproach() {
        approachTask?.cancel(); approachTask = nil
        approach = nil; approaching = false; approachNeedsRoute = false
        lastApproachRequest = .distantPast
    }

    // Guidance to the start uses its own Mapbox route. The practice session is
    // not updated until the car reaches the start in the route's direction.
    private func beginApproach() {
        guard let session else { return }
        approach = StartApproach(firstLeg: session.original[0])
        approaching = true; approachNeedsRoute = true
        instruction = "Finding a route to the practice start…"; distanceToTurn = ""
        record("approach_started"); updateStatus()
        if !rehearsal { requestApproachRoute() }
    }

    private func requestApproachRoute() {
        guard approaching, approachNeedsRoute, approachTask == nil, let provider, let approach,
              Date().timeIntervalSince(lastApproachRequest) >= 15,
              let location = latest, qualityFix(location).usable(now: Date().timeIntervalSince1970) else { return }
        lastApproachRequest = Date()
        var origin = Waypoint(coordinate: location.coordinate)
        if location.course >= 0 && location.speed >= 2 { origin.heading = location.course; origin.headingAccuracy = 45 }
        var destination = Waypoint(coordinate: approach.start.coordinate, name: "the practice route start")
        destination.heading = approach.heading; destination.headingAccuracy = 40
        let options = routeOptions([origin, destination])
        if location.speed >= 2 { options.initialManeuverAvoidanceRadius = max(80, location.speed * 8) }
        let requestGeneration = generation
        approachTask = Task { [weak self] in
            // A request that never answers would otherwise block every retry.
            let outcome = await Self.routes(provider.mapboxNavigation.routingProvider().calculateRoutes(options: options),
                                            timeout: Self.connectorRequestTimeout)
            guard let self, !Task.isCancelled, self.generation == requestGeneration, self.driving, self.approaching else { return }
            self.approachTask = nil
            if let routes = outcome.routes, let current = self.latest {
                let route = routes.mainRoute.route
                let points = route.shape?.coordinates.map(\.point) ?? []
                let uturn = route.legs.flatMap(\.steps).contains { $0.maneuverDirection == .uTurn }
                if approach.accepts(Path(points), from: self.qualityFix(current), now: Date().timeIntervalSince1970,
                                    duration: route.expectedTravelTime, containsUTurn: uturn) {
                    self.approachNeedsRoute = false
                    self.approachPath = Path(points)
                    self.approachInstructions = route.legs.flatMap(\.steps).map(\.instructions)
                    if self.rehearsal, self.approachTrace == nil, let departure = self.wrongTurnPath {
                        self.approachTrace = Path(points + departure.points); self.traceAlong = 0
                    }
                    self.sdkOffRoute = false
                    provider.mapboxNavigation.tripSession().startActiveGuidance(with: routes, startLegIndex: 0)
                    self.guidanceMuted = self.voiceOff || self.gpsSuspended
                    self.record("approach_route_ready"); self.updateStatus()
                    return
                }
            }
            self.record("approach_route_unavailable")
            if self.rehearsal { self.failReplay("no_acceptable_approach_route"); return }
            self.instruction = "Drive to the Warley Hill start yourself. Practice begins when you reach it heading south."
            self.distanceToTurn = ""
            provider.mapboxNavigation.tripSession().setToIdle()
        }
    }

    private func receiveApproach(_ f: Fix, now: TimeInterval) {
        if gpsSuspended, f.usable(now: now) {
            gpsSuspended = false; record("gps_recovered")
            guidanceMuted = voiceOff
            updateStatus()
        }
        let event = approach?.update(f, now: now, offRoute: sdkOffRoute && !approachNeedsRoute) ?? .none
        if rehearsal, !replaySnapshots.isEmpty {
            replaySnapshots[replaySnapshots.count - 1].coreEvent = event == .none ? "approach" : "approach_\(event)"
            writeAutomationReport()
        }
        switch event {
        case .arrived:
            record("start_reached")
            beginPractice(afterApproach: true)
        case .needsRoute:
            record("approach_rerouting")
            approachNeedsRoute = true; requestApproachRoute()
        case .none:
            if approachNeedsRoute { requestApproachRoute() }
        }
    }

    private func beginPractice(afterApproach: Bool = false) {
        guard let provider, let originalRoutes else { return }
        resetApproach(); practiceBegan = true
        sdkOffRoute = false
        provider.mapboxNavigation.tripSession().startActiveGuidance(with: originalRoutes, startLegIndex: 0)
        guidanceMuted = voiceOff || (gpsSuspended)
        if rehearsal {
            // Continue the synthetic drive from where it reached the start.
            traceState = .wrongTurn
            traceAlong = latest.flatMap { wrongTurnPath?.project($0.coordinate.point)?.along } ?? 0
        }
        instruction = "Follow the practice route"; distanceToTurn = ""
        status = rehearsal ? "MISSED-TURN REHEARSAL · synthetic positions"
            : simulated ? "ON-ROUTE DEMO · missed turn not tested" : "Following the original practice route"
        if afterApproach { announce("You have reached the start. The practice route begins now.", priority: true) }
    }

    func stop() {
        guard driving else { return }
        let completed = session?.phase == .finished
        if !completed, !simulated, practiceBegan, let id = currentRoute?.id {
            onPracticeLogged?(id, false, session?.skipped.count ?? 0)
        }
        if !completed {
            if rehearsal { failReplay("stopped_before_recovery_completed") }
            record("stopped"); saveEvidence()
        }
        session?.stop(); recoveryTask?.cancel(); recoveryTask = nil; resetApproach(); generation = UUID()
        subscriptions.removeAll(); timer?.invalidate(); timer = nil
        traceTimer?.invalidate(); traceTimer = nil; canInjectMissedTurn = false
        muteGuidance(); provider?.mapboxNavigation.tripSession().setToIdle()
        locationManager.stopUpdatingLocation(); announcements.stopSpeaking(at: .immediate)
        driving = false; ready = false
        status = completed ? "Practice route complete. You can share the event report below." : "Test ended. You can share the event report below."
    }
    private func updateStatus() {
        guard let session else { return }
        if approaching {
            status = "Driving to the start · not part of practice"
            if rehearsal { status = "SYNTHETIC REHEARSAL · " + status }
            return
        }
        switch session.phase {
        case .following: status = "Original route · section \(session.leg + 1) of \(session.original.count) · \(session.skipped.count) reconnections"
        case .connecting(let target): status = "Reconnecting ahead · original section \(target.leg + 1)"
        case .finished: status = "Route finished · \(session.visitedLegs.count) sections driven · \(session.skipped.count) skipped ranges"
        default: break
        }
        if rehearsal { status = "SYNTHETIC REHEARSAL · " + status }
        else if simulated { status = "ON-ROUTE DEMO · " + status }
    }
    private func updateSpeedLimit(_ state: MapMatchingState) {
        let units = NavigationPreferences.current.units
        let limit = state.speedLimit.value?.converted(to: .metersPerSecond).value
        speedLimitText = state.speedLimit.value.map {
            String(Int($0.converted(to: units == .miles ? .milesPerHour : .kilometersPerHour).value.rounded()))
        }
        let speed = max(0, state.location.speed)
        let alert = speedWatch.update(speed: speed, limit: limit, time: state.location.timestamp.timeIntervalSince1970)
        overSpeedLimit = speedWatch.over
        if alert, NavigationPreferences.current.speedLimitAlarm, driving, !gpsSuspended {
            announce("Check your speed.")
        }
    }
    private func announce(_ text: String, priority: Bool = false) {
        guard !gpsSuspended, !voiceOff else { return }
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? AVAudioSession.sharedInstance().setActive(true)
        let speech = AVSpeechUtterance(string: text); speech.voice = AVSpeechSynthesisVoice(language: "en-GB")
        let id = ObjectIdentifier(speech)
        if priority { priorityUtterances.insert(id) }
        // Logged on every drive so a supervised road test shows what was said
        // and whether it finished; the text contains no position.
        if spokenLog.count < 500 {
            spokenIndex[id] = spokenLog.count
            spokenLog.append(SpokenRecord(seconds: Int(Date().timeIntervalSince(startedAt)), text: text, priority: priority, outcome: "pending"))
        }
        announcements.speak(speech)
    }
    /// A new direction replaces a stale one, but waits behind safety messages.
    private func speakGuidance(_ text: String) {
        if priorityUtterances.isEmpty { announcements.stopSpeaking(at: .immediate) }
        announce(text)
    }
    private func speechEnded(_ id: ObjectIdentifier, outcome: String) {
        priorityUtterances.remove(id)
        if let i = spokenIndex.removeValue(forKey: id), spokenLog.indices.contains(i) {
            spokenLog[i].outcome = outcome
            writeAutomationReport()
        }
    }
    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        Task { @MainActor [weak self] in self?.speechEnded(id, outcome: "spoken") }
    }
    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        Task { @MainActor [weak self] in self?.speechEnded(id, outcome: "cancelled") }
    }
    private func updateMilestoneDisplay() {
        recoveryMilestones = RecoveryMilestone.allCases.map {
            check.milestones.contains($0) ? "✓ \($0.rawValue)" : "○ \($0.rawValue)"
        }.joined(separator: "  ·  ")
    }
    @discardableResult private func mark(_ milestone: RecoveryMilestone) -> Bool {
        guard check.observe(milestone) else { failReplay(check.failure ?? "invalid_milestone"); return false }
        updateMilestoneDisplay(); writeAutomationReport(); return true
    }
    private func failReplay(_ reason: String) {
        guard rehearsal, traceState != .failed else { return }
        check.fail(reason); traceState = .failed
        status = "RECOVERY TEST FAILED · \(reason)"
        record("recovery_check_failed")
        guidanceMuted = true
        provider?.mapboxNavigation.tripSession().setToIdle()
        traceTimer?.invalidate(); traceTimer = nil
        timer?.invalidate(); timer = nil
        writeAutomationReport()
    }
    private func writeAutomationReport() {
        guard rehearsal, automationEnabled else { return }
        struct Report: Encodable {
            let state: String
            let milestones: [String]
            let failure: String?
            let wrongTurnEntered: Bool
            let maxRouteSeparationMetres: Int
            let maxActiveLegSeparationMetres: Int
            let maxHeadingDifferenceDegrees: Int
            let matchSnapshots: [ReplayMatchSnapshot]
            let events: [TestEvent]
            let originalLegs: [[[Double]]]
            let departurePoints: [[Double]]
            let approachPoints: [[Double]]
            let approachInstructions: [String]
            let speech: [SpokenRecord]
            let connector: ConnectorEvidence?
            let connectorCandidates: [ConnectorCandidate]
        }
        let state = check.passed ? "passed" : check.failure != nil ? "failed" : "running"
        let report = Report(state: state, milestones: check.milestones.map(\.rawValue),
                            failure: check.failure, wrongTurnEntered: enteredWrongRoad,
                            maxRouteSeparationMetres: Int(maxOriginalSeparation.rounded()),
                            maxActiveLegSeparationMetres: Int(maximumActiveLegSeparation.rounded()),
                            maxHeadingDifferenceDegrees: Int(maximumHeadingDifference.rounded()),
                            matchSnapshots: replaySnapshots, events: events,
                            originalLegs: session?.original.map { $0.points.map { [$0.latitude, $0.longitude] } } ?? [],
                            departurePoints: wrongTurnPath?.points.map { [$0.latitude, $0.longitude] } ?? [],
                            approachPoints: approachPath?.points.map { [$0.latitude, $0.longitude] } ?? [],
                            approachInstructions: approachInstructions,
                            speech: spokenLog,
                            connector: connectorEvidence,
                            connectorCandidates: connectorLog)
        guard let directory = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first else { return }
        try? JSONEncoder().encode(report).write(to: directory.appendingPathComponent("recovery-check.json"), options: .atomic)
    }
    func automaticRecoveryCheck(token: String) async {
        guard automationEnabled else { return }
        await prepare(token: token, simulated: true, rehearsal: true)
        if ready { start() }
        else {
            self.rehearsal = true
            check.fail("route_preparation_failed")
            record("route_preparation_failed")
            writeAutomationReport()
        }
    }
    private func record(_ event: String) {
        events.append(.init(seconds: Int(Date().timeIntervalSince(startedAt)), event: event, leg: session?.leg ?? 0))
        writeAutomationReport()
    }
    private func saveEvidence() {
        guard let session else { return }
        let info = Bundle.main.infoDictionary
        let report = TestEvidence(appVersion: info?["CFBundleShortVersionString"] as? String ?? "?",
                                  appBuild: info?["CFBundleVersion"] as? String ?? "?", routeId: currentRoute?.id,
                                  simulated: simulated, missedTurnRehearsal: rehearsal, endedAt: Date(),
                                  completedLegs: session.visitedLegs.sorted(), skipped: session.skipped, events: events,
                                  speech: spokenLog, connectorCandidates: connectorLog)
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

/// Lets exactly one of several racing tasks resume a continuation.
final class ResumeOnce: @unchecked Sendable {
    private let lock = NSLock()
    private var claimed = false
    func claim() -> Bool {
        lock.lock(); defer { lock.unlock() }
        if claimed { return false }
        claimed = true; return true
    }
}

extension CLLocationCoordinate2D { var point: RouteCore.Point { RouteCore.Point(latitude, longitude) } }
extension RouteCore.Point { var coordinate: CLLocationCoordinate2D { .init(latitude: latitude, longitude: longitude) } }
extension CLLocation {
    var fix: Fix { Fix(point: coordinate.point, time: timestamp.timeIntervalSince1970, accuracy: horizontalAccuracy,
                       course: course >= 0 ? course : nil, speed: max(0, speed)) }
}
