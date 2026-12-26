import Foundation
import Combine

let log = LogManager.shared
var checks = 0
func check(_ condition: @autoclosure () -> Bool, _ message: String) {
    checks += 1
    guard condition() else {
        fputs("FAIL: \(message)\n", stderr)
        exit(1)
    }
}
func drain() {
    RunLoop.main.run(until: Date().addingTimeInterval(0.55))
}
func reset() {
    log.setRoutineSuppression(false)
    log.clearLogs()
    drain()
}

reset()
var publications = 0
let subscription = log.$logs.dropFirst().sink { _ in publications += 1 }
let start = Date()
DispatchQueue.concurrentPerform(iterations: 150_000) { i in
    log.addInfoLog("flood \(i)")
}
// Main is deliberately not draining during the concurrent calls.
for i in 0..<100 { log.addWarningLog("additional warning \(i)") }
for i in 0..<16 { log.addErrorLog("priority \(i)") }
check(publications == 0, "no inline publications under flood")
drain()
check(publications == 1, "one publication for a blocked-main burst")
check(log.logs.filter { $0.type == .info }.count == 48, "routine quota")
check(log.errorCount == 16, "errors reserved despite routine and warning floods")
check(log.logs.count == 81, "48 routine + 16 warning + 16 error + one summary")
check(log.logs.last?.message == "Log rate limit: dropped 150036 messages since the last update", "exact drop count")
print("Flood: 150,116 input events, one UI publication, \(log.logs.count) retained, \(Date().timeIntervalSince(start))s including drain")

log.addInfoLog("a new interval")
drain()
check(log.logs.last?.message == "a new interval", "quota replenishes")
check(publications == 2, "next interval published")

reset()
log.setRoutineSuppression(true)
log.addInfoLog("suppressed info")
log.addDebugLog("suppressed debug")
log.addErrorLog("ERROR: retained failure")
log.addWarningLog("Warning: retained warning")
drain()
check(log.logs.map(\.message) == ["retained failure", "retained warning"], "quiet mode retains priority")
check(log.errorCount == 1, "retained error count")
log.setRoutineSuppression(false)
log.addInfoLog("restored info")
drain()
check(log.logs.last?.message == "restored info", "quiet mode reversible")

reset()
let entries = (0..<1500).map {
    LogManager.LogEntry(timestamp: Date(), type: $0 % 2 == 0 ? .error : .info,
                        message: "import \($0)")
}
log.setLogs(entries)
drain()
check(log.logs.count == 1000, "setLogs cap")
check(log.logs.first?.id == entries[500].id, "retained imported IDs and order")
check(log.errorCount == 500, "correct count after truncation")
log.appendLogs(Array(entries.suffix(10)), maxTotal: 5)
drain()
check(log.logs.map(\.id) == entries.suffix(5).map(\.id), "append cap")
check(log.errorCount == 2, "correct count after eviction")
log.appendLogs(entries, maxTotal: -1)
drain()
check(log.logs.isEmpty && log.errorCount == 0, "negative cap is safely clamped")

reset()
log.addErrorLog(String(repeating: "é", count: 50_000))
drain()
check(log.logs[0].message.utf8.count <= 2050, "bounded long UTF-8 message")
log.addInfoLog("discard on clear")
log.clearLogs()
log.addWarningLog("after clear")
drain()
check(log.logs.map(\.message) == ["after clear"], "clear ordering")
check(log.errorCount == 0, "clear resets retained errors")

// Observers may synchronously reenter addLog from Published.willSet.
reset()
var reentered = false
let reentrant = log.$logs.dropFirst().sink { _ in
    if !reentered { reentered = true; log.addWarningLog("observer reentry") }
}
log.addInfoLog("trigger observer")
drain()
drain()
check(log.logs.last?.message == "observer reentry", "no lock held while publishing")
withExtendedLifetime((subscription, reentrant)) {}
print("PASS: \(checks) assertions")
