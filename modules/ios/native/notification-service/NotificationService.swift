// Runs for every push that carries mutable-content. A push of an alert with an alarm (`alarm.fire`) becomes an AlarmKit alarm
// that rings through the silent switch and Focus; the notification itself always goes on, as the fallback.
import ActivityKit
import AlarmKit
import CryptoKit
import os
import SwiftUI
import UserNotifications

class NotificationService: UNNotificationServiceExtension {
  private var deliver: ((UNNotificationContent) -> Void)?
  private var content: UNMutableNotificationContent?

  override func didReceive(_ request: UNNotificationRequest, withContentHandler contentHandler: @escaping (UNNotificationContent) -> Void) {
    let content = (request.content.mutableCopy() as? UNMutableNotificationContent) ?? UNMutableNotificationContent()
    self.content = content
    deliver = contentHandler
    let info = request.content.userInfo
    guard #available(iOS 26.0, *), let alarm = info["alarm"] as? [String: Any], let fire = (alarm["fire"] as? NSNumber)?.int64Value else {
      finish()
      return
    }
    let title = content.title
    let link = info["link"] as? String ?? ""
    Task {
      // Ringing alarm and notification sound at once would be the same marimba twice, out of step.
      if await AlertAlarm.ring(fire: fire, title: title, link: link) { content.sound = nil }
      self.finish()
    }
  }

  override func serviceExtensionTimeWillExpire() {
    finish()
  }

  private func finish() {
    guard let deliver, let content else { return }
    self.deliver = nil
    deliver(content)
  }
}

@available(iOS 26.0, *)
struct AlertAlarmMetadata: AlarmMetadata {}

@available(iOS 26.0, *)
enum AlertAlarm {
  private static let rung = "tc.alarm.rungFires"
  // Read back with `log collect` from the phone: without it a push that did not ring says nothing about why.
  private static let log = Logger(subsystem: "dev.tradingcenter.app", category: "alarm")
  // UUID v5 namespace of this app's alarms: the same fire is the same alarm id, so a push delivered twice rings once.
  private static let namespace = UUID(uuidString: "6f1c2a8e-3b7d-5e94-a0c1-7d2b9e4f6a13")!

  static func id(fire: Int64) -> UUID {
    var bytes = withUnsafeBytes(of: namespace.uuid) { Array($0) }
    bytes.append(contentsOf: Array("fire:\(fire)".utf8))
    var hash = Array(Insecure.SHA1.hash(data: bytes)).prefix(16).map { $0 }
    hash[6] = (hash[6] & 0x0F) | 0x50
    hash[8] = (hash[8] & 0x3F) | 0x80
    return UUID(uuid: (hash[0], hash[1], hash[2], hash[3], hash[4], hash[5], hash[6], hash[7],
                       hash[8], hash[9], hash[10], hash[11], hash[12], hash[13], hash[14], hash[15]))
  }

  static func ring(fire: Int64, title: String, link: String) async -> Bool {
    let manager = AlarmManager.shared
    // No look at the permission first: a cold extension does not read `.authorized` from `authorizationState` even when it
    // was given, and `requestAuthorization` is refused here (10 Dec 2026). `schedule` rings, asks or throws by itself.
    let defaults = UserDefaults.standard
    var fires = defaults.array(forKey: rung) as? [Int64] ?? []
    if fires.contains(fire) { return true }
    let id = id(fire: fire)
    let open = AlarmButton(text: "Otwórz", textColor: .white, systemImageName: "arrow.up.forward.app")
    let heading = LocalizedStringResource(String.LocalizationValue(title))
    let alert: AlarmPresentation.Alert
    if #available(iOS 26.1, *) {
      alert = AlarmPresentation.Alert(title: heading, secondaryButton: open, secondaryButtonBehavior: .custom)
    } else {
      let stop = AlarmButton(text: "Wyłącz", textColor: .white, systemImageName: "stop.circle")
      alert = AlarmPresentation.Alert(title: heading, stopButton: stop, secondaryButton: open, secondaryButtonBehavior: .custom)
    }
    let attributes = AlarmAttributes<AlertAlarmMetadata>(presentation: AlarmPresentation(alert: alert), tintColor: Color(red: 0.30, green: 0.64, blue: 1.0))
    let configuration = AlarmManager.AlarmConfiguration<AlertAlarmMetadata>.alarm(
      schedule: .fixed(Date().addingTimeInterval(1)),
      attributes: attributes,
      secondaryIntent: AlarmOpenIntent(alarmID: id.uuidString, link: link),
      sound: .named("marimba.caf")
    )
    do {
      _ = try await manager.schedule(id: id, configuration: configuration)
    } catch {
      log.error("fire \(fire, privacy: .public) did not ring: \(String(describing: error), privacy: .public)")
      return false
    }
    log.notice("fire \(fire, privacy: .public) rings")
    fires.append(fire)
    defaults.set(Array(fires.suffix(50)), forKey: rung)
    return true
  }
}
