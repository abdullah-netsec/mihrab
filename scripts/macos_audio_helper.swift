import AVFoundation
import Foundation

guard CommandLine.arguments.count >= 2,
      let streamURL = URL(string: CommandLine.arguments[1]) else {
    fputs("Usage: mihrab-audio <url> [volume_0_100]\n", stderr)
    exit(1)
}

let initialVol: Int = {
    if CommandLine.arguments.count >= 3, let parsed = Int(CommandLine.arguments[2]) {
        return max(0, min(100, parsed))
    }
    return 75
}()

let player = AVPlayer(url: streamURL)
player.automaticallyWaitsToMinimizeStalling = true
player.volume = Float(initialVol) / 100.0
player.isMuted = (initialVol == 0)

var started = false
let connectStart = Date()
var stallStart: Date? = nil
var shuttingDown = false

func emit(_ line: String) {
    print(line)
    fflush(stdout)
}

func stopAndExit(_ code: Int32) -> Never {
    shuttingDown = true
    player.pause()
    player.replaceCurrentItem(with: nil)
    exit(code)
}

_ = NotificationCenter.default.addObserver(
    forName: .AVPlayerItemDidPlayToEndTime,
    object: nil,
    queue: .main
) { _ in
    if !shuttingDown {
        emit("ENDED:0")
        stopAndExit(0)
    }
}

_ = NotificationCenter.default.addObserver(
    forName: .AVPlayerItemFailedToPlayToEndTime,
    object: nil,
    queue: .main
) { _ in
    if !shuttingDown {
        emit("ENDED:failed")
        stopAndExit(1)
    }
}

DispatchQueue.global(qos: .utility).async {
    while let line = readLine() {
        let trimmed = line.trimmingCharacters(in: .whitespacesAndNewlines)
        if trimmed == "QUIT" {
            DispatchQueue.main.async {
                stopAndExit(0)
            }
            return
        }
        if trimmed.hasPrefix("VOL:"), let parsed = Int(trimmed.dropFirst(4)) {
            let clamped = max(0, min(100, parsed))
            DispatchQueue.main.async {
                player.volume = Float(clamped) / 100.0
                player.isMuted = (clamped == 0)
            }
        }
    }
    DispatchQueue.main.async {
        stopAndExit(0)
    }
}

player.play()

Timer.scheduledTimer(withTimeInterval: 0.15, repeats: true) { _ in
    if shuttingDown {
        return
    }
    if player.status == .failed || player.currentItem?.status == .failed {
        emit("ENDED:failed")
        stopAndExit(1)
    }

    let tcs = player.timeControlStatus
    if !started {
        if tcs == .playing {
            started = true
            stallStart = nil
            emit("PLAYING")
        } else if Date().timeIntervalSince(connectStart) > 12.0 {
            emit("TIMEOUT")
            stopAndExit(2)
        }
    } else {
        if tcs == .playing {
            stallStart = nil
        } else if tcs == .waitingToPlayAtSpecifiedRate {
            if stallStart == nil {
                stallStart = Date()
            } else if Date().timeIntervalSince(stallStart!) > 15.0 {
                emit("STALLED")
                stopAndExit(3)
            }
        } else {
            emit("ENDED:0")
            stopAndExit(0)
        }
    }
}

RunLoop.main.run()
