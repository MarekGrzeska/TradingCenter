// The alarm's "Otwórz" button. Compiled into the app and the extension (the alarm names the type); it runs in the app, which
// picks the link up when it comes to the foreground (modules/alarm, `takePendingLink`).
import AlarmKit
import AppIntents
import Foundation

@available(iOS 26.0, *)
struct AlarmOpenIntent: LiveActivityIntent {
  static let pendingLinkKey = "tc.alarm.pendingLink"
  static var title: LocalizedStringResource = "Otwórz alert"
  static var openAppWhenRun = true
  static var isDiscoverable = false

  @Parameter(title: "Alarm") var alarmID: String
  @Parameter(title: "Link") var link: String

  init() {}

  init(alarmID: String, link: String) {
    self.alarmID = alarmID
    self.link = link
  }

  func perform() async throws -> some IntentResult {
    UserDefaults.standard.set(link, forKey: Self.pendingLinkKey)
    if let id = UUID(uuidString: alarmID) { try? AlarmManager.shared.stop(id: id) }
    return .result()
  }
}
