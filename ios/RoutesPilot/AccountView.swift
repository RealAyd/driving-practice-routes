import AuthenticationServices
import GoogleSignInSwift
import RouteCore
import SwiftUI

/// Menu row: who is signed in, or an invitation to sign in.
struct AccountRow: View {
    @EnvironmentObject private var accounts: AccountStore

    var body: some View {
        NavigationLink { AccountView() } label: {
            if let account = accounts.account {
                Label {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(account.displayName)
                        Text("Signed in with \(account.provider.label)").font(.caption).foregroundStyle(.secondary)
                    }
                } icon: { Image(systemName: "person.crop.circle.fill") }
            } else {
                Label("Sign in", systemImage: "person.crop.circle")
            }
        }
    }
}

struct AccountView: View {
    @EnvironmentObject private var accounts: AccountStore
    @Environment(\.colorScheme) private var colorScheme
    @State private var confirmDelete = false

    var body: some View {
        List {
            if let account = accounts.account {
                Section {
                    LabeledContent("Name", value: account.name ?? "Not shared")
                    LabeledContent("Email", value: account.email ?? "Not shared")
                    LabeledContent("Signed in with", value: account.provider.label)
                } footer: {
                    Text("Your account is kept only on this iPhone. Practice history stays on this iPhone too.")
                }
                Section {
                    Button("Sign out") { accounts.signOut() }
                    Button("Delete account from this iPhone", role: .destructive) { confirmDelete = true }
                } footer: {
                    Text(account.provider == .apple
                         ? "To stop sharing your Apple ID with this app, go to iPhone Settings > your name > Sign in with Apple."
                         : "Deleting also disconnects this app from your Google account.")
                }
            } else {
                Section {
                    SignInWithAppleButton(.signIn, onRequest: accounts.configure, onCompletion: accounts.completeApple)
                        .signInWithAppleButtonStyle(colorScheme == .dark ? .white : .black)
                        .frame(height: 48)
                        .accessibilityIdentifier("signInApple")
                    if accounts.googleAvailable {
                        GoogleSignInButton(scheme: colorScheme == .dark ? .dark : .light, style: .wide) {
                            accounts.signInWithGoogle()
                        }
                        .frame(height: 48)
                        .disabled(accounts.busy)
                        .accessibilityIdentifier("signInGoogle")
                    }
                } header: {
                    Text("Sign in")
                } footer: {
                    Text("Signing in is optional. Your account is kept only on this iPhone; routes and practice work without it.")
                }
            }
            if let message = accounts.message {
                Section { Text(message).foregroundStyle(.secondary) }
            }
        }
        .navigationTitle("Account")
        .confirmationDialog("Delete your account from this iPhone?", isPresented: $confirmDelete, titleVisibility: .visible) {
            Button("Delete account", role: .destructive) { accounts.deleteFromThisPhone() }
        } message: {
            Text("This signs you out and removes your account details from this iPhone. Practice history is not affected.")
        }
    }
}
