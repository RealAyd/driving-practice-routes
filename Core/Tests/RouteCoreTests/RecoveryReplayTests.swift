import XCTest
@testable import RouteCore
final class RecoveryReplayTests: XCTestCase {
    func testFourMilestonesMustArriveInOrder() {
        var check = RecoveryCheck()
        XCTAssertFalse(check.passed)
        for milestone in RecoveryMilestone.allCases { XCTAssertTrue(check.observe(milestone)) }
        XCTAssertTrue(check.passed)
    }
    func testCannotFinishWithoutRejoining() {
        var check = RecoveryCheck()
        XCTAssertTrue(check.observe(.deviationConfirmed))
        XCTAssertTrue(check.observe(.connectorAccepted))
        XCTAssertFalse(check.observe(.remainderCompleted))
        XCTAssertFalse(check.passed)
        XCTAssertNotNil(check.failure)
    }
    func testDuplicateEvidenceFails() {
        var check = RecoveryCheck()
        XCTAssertTrue(check.observe(.deviationConfirmed))
        XCTAssertFalse(check.observe(.deviationConfirmed))
        XCTAssertFalse(check.passed)
    }
    func testMappedGeometryStopsAtEnd() {
        let p = Path([Point(51.611609,0.2987554),Point(51.6109,0.2992),Point(51.608063,0.301376)])
        var sampler = RecoveryReplay(path:p)!
        var count = 0
        while let sample = sampler.advance(metres:12) {
            XCTAssertTrue(sample.bearing.isFinite)
            count += 1; XCTAssertLessThan(count,200)
        }
        XCTAssertTrue(sampler.finished)
        XCTAssertNil(sampler.advance(metres:12))
    }
}
