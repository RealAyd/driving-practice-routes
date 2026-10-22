import Foundation

/// The practice route is split into sections at internal checkpoints, which
/// Mapbox treats as destinations ("You will arrive at Warley Hill checkpoint 1").
/// Learners must hear only real manoeuvres there, so arrival sentences are
/// removed except at the true end of a route.
public enum GuidanceText {
    public static func practice(_ text: String, intermediateArrival: Bool) -> String? {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return nil }
        guard intermediateArrival else { return trimmed }
        var sentences: [String] = []
        var current = ""
        for character in trimmed {
            current.append(character)
            if ".!?".contains(character) { sentences.append(current); current = "" }
        }
        if !current.trimmingCharacters(in: .whitespaces).isEmpty { sentences.append(current) }
        let kept = sentences.map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty && !$0.lowercased().contains("arrive") }
        guard !kept.isEmpty else { return nil }
        return kept.joined(separator: " ")
    }
}
