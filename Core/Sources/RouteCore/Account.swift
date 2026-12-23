import Foundation

public enum SignInProvider: String, Codable, Sendable, CaseIterable {
    case apple, google
    public var label: String { self == .apple ? "Apple" : "Google" }
}

/// A learner signed in on this iPhone. The account lives only on the device in
/// this version: nothing is sent to a server. `appUserID` is stable across
/// sign-ins so subscriptions (RevenueCat) and a future server account can use it.
public struct LearnerAccount: Codable, Equatable, Sendable {
    public let provider: SignInProvider
    /// Apple's `user` identifier or Google's account ID (the token's `sub`).
    public let userID: String
    public var email: String?
    public var name: String?
    public var signedInAt: Date

    public init(provider: SignInProvider, userID: String, email: String? = nil, name: String? = nil, signedInAt: Date) {
        self.provider = provider; self.userID = userID
        self.email = LearnerAccount.clean(email); self.name = LearnerAccount.clean(name); self.signedInAt = signedInAt
    }

    public var appUserID: String { "\(provider.rawValue):\(userID)" }

    public var displayName: String { name ?? email ?? "\(provider.label) account" }

    /// Apple gives the name and email only on the first sign-in, so signing in
    /// again as the same person keeps what was saved before.
    public func updated(with newer: LearnerAccount) -> LearnerAccount {
        guard newer.provider == provider, newer.userID == userID else { return newer }
        return LearnerAccount(provider: provider, userID: userID, email: newer.email ?? email,
                              name: newer.name ?? name, signedInAt: newer.signedInAt)
    }

    /// "Given Family" from optional parts, or nil when both are empty.
    public static func fullName(given: String?, family: String?) -> String? {
        clean([given, family].compactMap { clean($0) }.joined(separator: " "))
    }

    private static func clean(_ text: String?) -> String? {
        guard let t = text?.trimmingCharacters(in: .whitespacesAndNewlines), !t.isEmpty else { return nil }
        return t
    }
}
