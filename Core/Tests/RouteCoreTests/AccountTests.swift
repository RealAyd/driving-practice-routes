import XCTest
@testable import RouteCore

final class AccountTests: XCTestCase {
    let day = Date(timeIntervalSince1970: 1_800_000_000)

    func testAppUserIDIsStableAndProviderScoped() {
        let a = LearnerAccount(provider: .apple, userID: "001.abc", signedInAt: day)
        let g = LearnerAccount(provider: .google, userID: "001.abc", signedInAt: day)
        XCTAssertEqual(a.appUserID, "apple:001.abc")
        XCTAssertNotEqual(a.appUserID, g.appUserID)
    }

    func testAppleSecondSignInKeepsNameAndEmail() {
        let first = LearnerAccount(provider: .apple, userID: "u", email: "x@privaterelay.appleid.com", name: "Sam Lee", signedInAt: day)
        let again = LearnerAccount(provider: .apple, userID: "u", signedInAt: day.addingTimeInterval(60))
        let merged = first.updated(with: again)
        XCTAssertEqual(merged.name, "Sam Lee")
        XCTAssertEqual(merged.email, "x@privaterelay.appleid.com")
        XCTAssertEqual(merged.signedInAt, day.addingTimeInterval(60))
        // A different person replaces the saved account entirely.
        let other = LearnerAccount(provider: .apple, userID: "v", signedInAt: day)
        XCTAssertNil(first.updated(with: other).name)
    }

    func testDisplayNameAndCleaning() {
        XCTAssertEqual(LearnerAccount(provider: .google, userID: "1", email: " a@b.com ", name: "  ", signedInAt: day).displayName, "a@b.com")
        XCTAssertEqual(LearnerAccount(provider: .apple, userID: "1", signedInAt: day).displayName, "Apple account")
        XCTAssertEqual(LearnerAccount.fullName(given: "Sam", family: nil), "Sam")
        XCTAssertNil(LearnerAccount.fullName(given: " ", family: nil))
    }

    func testRoundTrip() throws {
        let a = LearnerAccount(provider: .google, userID: "123", email: "a@b.com", name: "A B", signedInAt: day)
        XCTAssertEqual(try JSONDecoder().decode(LearnerAccount.self, from: JSONEncoder().encode(a)), a)
    }
}
