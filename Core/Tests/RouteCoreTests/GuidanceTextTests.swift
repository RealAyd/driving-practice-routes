import XCTest
@testable import RouteCore

final class GuidanceTextTests: XCTestCase {
    func testIntermediateArrivalIsSilent() {
        XCTAssertNil(GuidanceText.practice("You will arrive at Warley Hill checkpoint 1", intermediateArrival: true))
        XCTAssertNil(GuidanceText.practice("You have arrived at Warley Hill checkpoint 1.", intermediateArrival: true))
    }
    func testManoeuvreBeforeIntermediateArrivalIsKept() {
        XCTAssertEqual(GuidanceText.practice("Turn right onto Queen Street. Then, in 300 feet, You will arrive at Warley Hill checkpoint 3.",
                                             intermediateArrival: true), "Turn right onto Queen Street.")
        XCTAssertEqual(GuidanceText.practice("Drive south on Warley Hill, B186.", intermediateArrival: true),
                       "Drive south on Warley Hill, B186.")
    }
    func testFinalArrivalAndOtherRoutesAreUnchanged() {
        XCTAssertEqual(GuidanceText.practice("You have arrived at your practice route.", intermediateArrival: false),
                       "You have arrived at your practice route.")
        XCTAssertNil(GuidanceText.practice("   ", intermediateArrival: false))
    }
}
