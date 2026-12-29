// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// Holds the device on the network for as long as the app runs.
import Foundation
import VSCControl

/// One connection to the service that is open for the whole life of the app, whether anybody looks or not. The service takes the device off the
/// network when it ends, so Quit, Force Quit, a crash and logging out all come to the same, without anything that would have to be sent then.
@MainActor
final class Presence {
    /// Until the next try when the service is away, for example while it is updated.
    private static let retryAfter = Duration.seconds(1)

    private let path: String
    private var connection: ServiceConnection?

    init(path: String) {
        self.path = path
        connect()
    }

    private func connect() {
        let made = ServiceConnection(path: path) { [weak self] event in
            guard case .closed = event else { return }
            Task { @MainActor in
                try? await Task.sleep(for: Self.retryAfter)
                self?.connect()
            }
        }
        connection = made
        made.open()
        made.send(.hold)
    }
}
