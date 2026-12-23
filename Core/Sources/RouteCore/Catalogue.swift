import Foundation

/// A driving test centre. Positions are approximate unless field verified.
public struct TestCentre: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let name: String
    public let address: String
    public let postcode: String
    public let latitude: Double
    public let longitude: Double
    public let locationNote: String?
    public var point: Point { Point(latitude, longitude) }
}

/// A practice route around a centre. Geometry is requested from Mapbox at the
/// time of practice from the checkpoints in `resource`.
public struct CatalogueRoute: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let centreId: String
    public let name: String
    public let summary: String
    public let resource: String
    public let status: String
    /// Only routes with a mapped missed-turn scenario offer the synthetic rehearsal.
    public let rehearsal: Bool
    public var fieldVerified: Bool { status == "field_verified" }
    /// Approved by the library owner from automated evidence; not driven to verify it.
    public var approved: Bool { status.hasPrefix("approved") }
    /// Injected only into simulator test builds; never published.
    public var testOnly: Bool { status == "candidate_test_only" }
    /// "car", "motorcycle" or "lorry"; absent in older catalogues (car).
    public var vehicle: String? = nil
    /// An unknown value reads as car rather than refusing the catalogue.
    public var vehicleKind: VehicleKind { vehicle.flatMap(VehicleKind.init(rawValue:)) ?? .car }
}

public struct Catalogue: Codable, Equatable, Sendable {
    public let centres: [TestCentre]
    public let routes: [CatalogueRoute]

    public init(centres: [TestCentre], routes: [CatalogueRoute]) throws {
        self.centres = centres; self.routes = routes
        try validate()
    }
    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        centres = try c.decode([TestCentre].self, forKey: .centres)
        routes = try c.decode([CatalogueRoute].self, forKey: .routes)
        try validate()
    }
    private func validate() throws {
        let centreIds = Set(centres.map(\.id))
        guard centreIds.count == centres.count, Set(routes.map(\.id)).count == routes.count,
              routes.allSatisfy({ centreIds.contains($0.centreId) && !$0.resource.isEmpty }),
              centres.allSatisfy({ abs($0.latitude) <= 90 && abs($0.longitude) <= 180 }) else {
            throw CatalogueError.invalid
        }
    }

    public func routes(for centre: TestCentre) -> [CatalogueRoute] { routes.filter { $0.centreId == centre.id } }
    public func centre(for route: CatalogueRoute) -> TestCentre? { centres.first { $0.id == route.centreId } }

    /// Nearest first when a position is known, otherwise alphabetical. Matches
    /// name, address or postcode, ignoring case and spaces.
    public func centres(matching query: String, near position: Point?) -> [(centre: TestCentre, metres: Double?)] {
        let key = query.lowercased().replacingOccurrences(of: " ", with: "")
        let found = centres.filter { c in
            key.isEmpty || [c.name, c.address, c.postcode].contains {
                $0.lowercased().replacingOccurrences(of: " ", with: "").contains(key)
            }
        }
        let rows = found.map { ($0, position.map($0.point.distance)) }
        return rows.sorted { a, b in
            switch (a.1, b.1) {
            case let (x?, y?): return x < y
            default: return a.0.name < b.0.name
            }
        }
    }

    /// The neighbouring route at a centre, for the route screen's arrows.
    public func route(after route: CatalogueRoute, offset: Int) -> CatalogueRoute? {
        let list = routes.filter { $0.centreId == route.centreId }
        guard let i = list.firstIndex(of: route), list.indices.contains(i + offset) else { return nil }
        return list[i + offset]
    }
}

public enum CatalogueError: Error { case invalid }

/// What one learner has done on a route, kept only on their device.
public struct RouteRecord: Codable, Equatable, Sendable {
    public var attempts = 0
    public var completions = 0
    public var lastDriven: Date?
    /// Original sections skipped by missed-turn recovery on the latest attempt.
    public var lastSkippedSections = 0
    public var lastFinished = false
    public init() {}
}

public struct PracticeHistory: Codable, Equatable, Sendable {
    public private(set) var records: [String: RouteRecord] = [:]
    public init() {}

    public func record(for routeId: String) -> RouteRecord { records[routeId] ?? RouteRecord() }

    /// Only practice with live GPS counts; simulated rehearsals never do.
    public mutating func log(routeId: String, finished: Bool, skippedSections: Int, at date: Date) {
        var r = record(for: routeId)
        r.attempts += 1
        if finished { r.completions += 1 }
        r.lastDriven = date
        r.lastSkippedSections = max(0, skippedSections)
        r.lastFinished = finished
        records[routeId] = r
    }
    public mutating func reset() { records = [:] }
}

public enum DistanceUnits: String, Codable, CaseIterable, Sendable {
    case miles, kilometres

    /// Distance to the next manoeuvre, rounded the way UK road signs and sat-navs read.
    public func turnDistance(_ metres: Double) -> String {
        guard metres.isFinite, metres >= 0 else { return "" }
        switch self {
        case .miles:
            let yards = metres * 1.093613
            return yards < 176 ? "\(Int((yards / 10).rounded()) * 10) yards" : String(format: "%.1f miles", metres / 1609.344)
        case .kilometres:
            return metres < 1000 ? "\(Int((metres / 10).rounded()) * 10) m" : String(format: "%.1f km", metres / 1000)
        }
    }
    /// Route length or distance away, e.g. "6.1 mi" or "9.8 km".
    public func length(_ metres: Double) -> String {
        guard metres.isFinite, metres >= 0 else { return "" }
        return self == .miles ? String(format: "%.1f mi", metres / 1609.344) : String(format: "%.1f km", metres / 1000)
    }
}
