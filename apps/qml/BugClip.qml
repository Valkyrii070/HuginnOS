import QtQuick
import QtMultimedia

// A bug report's clip (the game's last 30 seconds), in Forge's bug report view. Kept in a file of its own so that
// a computer without video support still opens Forge (the view then shows the screenshot).
Item {
    id: clip
    property url source
    property url poster
    readonly property bool playing: player.playbackState === MediaPlayer.PlayingState
    readonly property real position: player.position
    readonly property real duration: player.duration
    property bool started: false
    function toggle() { if (playing) player.pause(); else { started = true; player.play() } }
    function seek(ms) { started = true; player.position = Math.max(0, Math.min(duration, ms)) }
    MediaPlayer { id: player; source: clip.source; videoOutput: out; audioOutput: AudioOutput { volume: 0.8 } }
    VideoOutput { id: out; anchors.fill: parent; fillMode: VideoOutput.PreserveAspectFit }
    Image { anchors.fill: parent; visible: !clip.started && clip.poster != ""; source: clip.poster; fillMode: Image.PreserveAspectFit; asynchronous: true }
}
