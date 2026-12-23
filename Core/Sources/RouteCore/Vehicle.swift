import Foundation

public enum VehicleKind: String, Codable, Sendable, CaseIterable {
    case car, motorcycle, lorry

    public var label: String {
        switch self {
        case .car: return "Car"
        case .motorcycle: return "Motorcycle"
        case .lorry: return "Lorry and bus"
        }
    }
    /// SF Symbols in preference order; the app shows the first one the system has.
    public var symbolNames: [String] {
        switch self {
        case .car: return ["car.fill"]
        case .motorcycle: return ["motorcycle", "scooter", "bicycle"]
        case .lorry: return ["truck.box.fill", "bus.fill"]
        }
    }
}

/// The vehicle a practice route was generated and checked for. The app routes
/// with the same restrictions, so Mapbox keeps to roads the checks accepted:
/// cars and motorcycles avoid motorways; a test lorry may use them but needs
/// roads that take its height, width and weight.
public struct VehicleProfile: Codable, Equatable, Sendable {
    public let kind: VehicleKind
    public let avoidsMotorways: Bool
    public let maxHeightMetres: Double?
    public let maxWidthMetres: Double?
    public let maxWeightTonnes: Double?

    public init(kind: VehicleKind, avoidsMotorways: Bool, maxHeightMetres: Double? = nil,
                maxWidthMetres: Double? = nil, maxWeightTonnes: Double? = nil) {
        self.kind = kind; self.avoidsMotorways = avoidsMotorways
        self.maxHeightMetres = maxHeightMetres; self.maxWidthMetres = maxWidthMetres; self.maxWeightTonnes = maxWeightTonnes
    }

    /// Hand-built routes and older route files carry no vehicle: they are car routes.
    public static let car = VehicleProfile(kind: .car, avoidsMotorways: true)

    /// Mapbox accepts 0–10 m for height and width and 0–100 t for weight. A value
    /// outside that range, or a lorry without all three, is not a usable profile.
    public var isValid: Bool {
        func within(_ v: Double?, _ hi: Double) -> Bool { v.map { $0 > 0 && $0 <= hi } ?? true }
        guard within(maxHeightMetres, 10), within(maxWidthMetres, 10), within(maxWeightTonnes, 100) else { return false }
        if kind == .lorry { return maxHeightMetres != nil && maxWidthMetres != nil && maxWeightTonnes != nil }
        return avoidsMotorways
    }
}
