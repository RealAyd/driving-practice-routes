import Foundation

public enum RecoveryMilestone: String, Codable, Equatable, Sendable, CaseIterable {
    case deviationConfirmed = "deviation_confirmed"
    case connectorAccepted = "connector_accepted"
    case originalRejoined = "original_rejoined"
    case remainderCompleted = "remainder_completed"
}
public struct RecoveryCheck: Sendable {
    public private(set) var milestones: [RecoveryMilestone] = []
    public private(set) var failure: String?
    public init() {}
    public var passed: Bool { failure == nil && milestones == RecoveryMilestone.allCases }
    @discardableResult public mutating func observe(_ milestone: RecoveryMilestone) -> Bool {
        guard failure == nil, let next = RecoveryMilestone.allCases.dropFirst(milestones.count).first,
              next == milestone else {
            fail("out_of_order_\(milestone.rawValue)"); return false
        }
        milestones.append(milestone); return true
    }
    public mutating func fail(_ code: String) {
        guard failure == nil else { return }
        failure = code
    }
}
public struct RecoveryReplay: Sendable {
    public let path: Path
    public private(set) var along = 0.0
    public init?(path: Path) {
        guard path.length > 30, path.points.count > 1 else { return nil }
        self.path = path
    }
    public var finished: Bool { along >= path.length }
    public mutating func advance(metres: Double) -> (point: Point, bearing: Double)? {
        guard !finished, metres.isFinite, metres > 0 else { return nil }
        along = min(path.length, along + metres)
        let points = path.points, offsets = path.offsets
        let i = (0..<(points.count - 1)).first { offsets[$0 + 1] >= along } ?? points.count - 2
        let span = max(0.001, offsets[i+1] - offsets[i])
        let ratio = min(1.0, max(0.0, (along - offsets[i]) / span))
        let a = points[i], b = points[i+1]
        return (Point(a.latitude + (b.latitude-a.latitude)*ratio,
                      a.longitude + (b.longitude-a.longitude)*ratio), a.bearing(to: b))
    }
}
