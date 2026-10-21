import XCTest
@testable import RouteCore

final class SpeedWatchTests: XCTestCase {
    let thirty = 13.4112 // 30 mph in m/s
    func testWithinToleranceNeverAlerts() {
        var w = SpeedWatch()
        for t in 0..<60 { XCTAssertFalse(w.update(speed: 15.5, limit: thirty, time: Double(t))) }
        XCTAssertFalse(w.over)
    }
    func testSustainedSpeedingAlertsAfterThreeSecondsThenEveryThirty() {
        var w = SpeedWatch()
        var alerts: [Int] = []
        for t in 0..<70 where w.update(speed: 17, limit: thirty, time: Double(t)) { alerts.append(t) }
        XCTAssertEqual(alerts, [3, 33, 63])
        XCTAssertTrue(w.over)
    }
    func testBriefExcursionOrUnknownLimitDoesNotAlert() {
        var w = SpeedWatch()
        XCTAssertFalse(w.update(speed: 17, limit: thirty, time: 0))
        XCTAssertFalse(w.update(speed: 17, limit: thirty, time: 2))
        XCTAssertFalse(w.update(speed: 12, limit: thirty, time: 3))
        XCTAssertFalse(w.update(speed: 17, limit: thirty, time: 4))
        XCTAssertFalse(w.update(speed: 30, limit: nil, time: 9))
        XCTAssertFalse(w.over)
    }
}
