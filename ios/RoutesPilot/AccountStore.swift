import AuthenticationServices
import Foundation
import GoogleSignIn
import RouteCore
import Security
import UIKit

/// Sign in with Apple or Google. The account is kept only on this iPhone, in
/// the Keychain: no server account exists yet, and nothing is uploaded.
@MainActor
final class AccountStore: ObservableObject {
    @Published private(set) var account: LearnerAccount?
    @Published var message: String?
    @Published private(set) var busy = false

    /// The iOS OAuth client ID from the build (Config.xcconfig GOOGLE_IOS_CLIENT_ID).
    /// Without it the Google button is hidden rather than offered and failing.
    static var googleClientID: String? {
        let id = (Bundle.main.object(forInfoDictionaryKey: "GIDClientID") as? String)?.trimmingCharacters(in: .whitespaces) ?? ""
        return id.hasSuffix(".apps.googleusercontent.com") ? id : nil
    }
    var googleAvailable: Bool { Self.googleClientID != nil }

    private var revocationObserver: NSObjectProtocol?

    init() {
        account = AccountKeychain.read()
        if let id = Self.googleClientID { GIDSignIn.sharedInstance.configuration = GIDConfiguration(clientID: id) }
        revocationObserver = NotificationCenter.default.addObserver(
            forName: ASAuthorizationAppleIDProvider.credentialRevokedNotification, object: nil, queue: .main) { [weak self] _ in
            Task { @MainActor in self?.forget(reason: "Your Apple ID stopped sharing with this app, so you have been signed out.") }
        }
    }

    /// At launch: an Apple ID that was revoked in Settings signs out here too;
    /// a Google session is restored silently, or the saved account is kept
    /// (it is only used on this iPhone).
    func refresh() {
        guard let account else { return }
        switch account.provider {
        case .apple:
            ASAuthorizationAppleIDProvider().getCredentialState(forUserID: account.userID) { state, _ in
                Task { @MainActor in
                    if state == .revoked || state == .notFound {
                        self.forget(reason: "Your Apple ID is no longer signed in to this app, so you have been signed out.")
                    }
                }
            }
        case .google:
            guard googleAvailable, GIDSignIn.sharedInstance.hasPreviousSignIn() else { return }
            GIDSignIn.sharedInstance.restorePreviousSignIn { _, _ in }
        }
    }

    // MARK: Apple

    func configure(_ request: ASAuthorizationAppleIDRequest) {
        request.requestedScopes = [.fullName, .email]
    }

    func completeApple(_ result: Result<ASAuthorization, Error>) {
        switch result {
        case .success(let authorization):
            guard let credential = authorization.credential as? ASAuthorizationAppleIDCredential else {
                message = "Apple sign-in did not return an Apple ID."; return
            }
            save(LearnerAccount(provider: .apple, userID: credential.user, email: credential.email,
                                name: LearnerAccount.fullName(given: credential.fullName?.givenName,
                                                              family: credential.fullName?.familyName),
                                signedInAt: Date()))
        case .failure(let error):
            if (error as? ASAuthorizationError)?.code == .canceled { return }
            message = "Apple sign-in did not finish: \(error.localizedDescription)"
        }
    }

    // MARK: Google

    func signInWithGoogle() {
        guard googleAvailable else { message = "Google sign-in is not set up in this build."; return }
        guard let presenter = Self.topViewController() else { message = "Google sign-in could not open."; return }
        busy = true
        GIDSignIn.sharedInstance.signIn(withPresenting: presenter) { result, error in
            Task { @MainActor in
                self.busy = false
                if let error {
                    if (error as NSError).code == -5 { return }  // kGIDSignInErrorCodeCanceled: the learner closed the sheet
                    self.message = "Google sign-in did not finish: \(error.localizedDescription)"; return
                }
                guard let user = result?.user, let id = user.userID else {
                    self.message = "Google sign-in did not return an account."; return
                }
                self.save(LearnerAccount(provider: .google, userID: id, email: user.profile?.email,
                                         name: user.profile?.name, signedInAt: Date()))
            }
        }
    }

    func handle(_ url: URL) { _ = GIDSignIn.sharedInstance.handle(url) }

    // MARK: Signing out

    func signOut() {
        if account?.provider == .google { GIDSignIn.sharedInstance.signOut() }
        forget(reason: nil)
    }

    /// Removes the account from this iPhone. For Google it also disconnects the
    /// app from the Google account; an Apple ID is disconnected in iPhone
    /// Settings (Apple ID > Sign in with Apple), which the app explains.
    func deleteFromThisPhone() {
        if account?.provider == .google {
            GIDSignIn.sharedInstance.disconnect { _ in }
        }
        forget(reason: "Your account has been removed from this iPhone.")
    }

    private func save(_ new: LearnerAccount) {
        let merged = account.map { $0.updated(with: new) } ?? new
        guard AccountKeychain.save(merged) else { message = "Could not save your sign-in on this iPhone."; return }
        account = merged
        message = nil
    }

    private func forget(reason: String?) {
        AccountKeychain.delete()
        account = nil
        message = reason
    }

    private static func topViewController() -> UIViewController? {
        let scene = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
            .first { $0.activationState == .foregroundActive } ?? UIApplication.shared.connectedScenes.first as? UIWindowScene
        var top = scene?.windows.first { $0.isKeyWindow }?.rootViewController ?? scene?.windows.first?.rootViewController
        while let presented = top?.presentedViewController { top = presented }
        return top
    }
}

/// The signed-in account in the Keychain, on this device only.
enum AccountKeychain {
    private static let base: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "routes.learner-account", kSecAttrAccount as String: "current"]

    static func read() -> LearnerAccount? {
        var query = base
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &result) == errSecSuccess, let data = result as? Data else { return nil }
        return try? JSONDecoder().decode(LearnerAccount.self, from: data)
    }

    @discardableResult static func save(_ account: LearnerAccount) -> Bool {
        guard let data = try? JSONEncoder().encode(account) else { return false }
        delete()
        var item = base
        item[kSecValueData as String] = data
        item[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        return SecItemAdd(item as CFDictionary, nil) == errSecSuccess
    }

    static func delete() { SecItemDelete(base as CFDictionary) }
}
