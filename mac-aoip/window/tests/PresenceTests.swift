// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// The app holds the device from its start on, and again when the service was away.
import Foundation
import Testing
@testable import ATSBVSC

@MainActor @Test func holdsTheDeviceWithoutAnybodyLooking() async throws {
    let fake = try FakeService()
    let presence = Presence(path: fake.path)
    try await Task.sleep(for: .milliseconds(500))
    #expect(fake.stop() == [#"{"hold":true}"#])
    let again = try FakeService(at: fake.path)
    try await Task.sleep(for: .seconds(2))
    #expect(again.stop() == [#"{"hold":true}"#], "the service was away and is back")
    withExtendedLifetime(presence) {}
}
