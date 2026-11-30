// The big thin clock top-left (Outfit 200, 132 px at 1440x900) and the date
// under it (Inter 500, 20 px), 6 px apart.
import QtQuick

Item {
    id: clock
    property Ui ui
    property string timeFormat: "HH:mm"
    property string dateFormat: "dddd, d MMMM"
    property date now: new Date()
    readonly property real s: ui.s
    // CSS line-height 0.95: the clock's line box is shorter than the font's
    // own height, so the digits sit higher than Qt puts them by itself
    readonly property real lineBox: 0.95 * 132 * s
    width: Math.max(time.implicitWidth, date.implicitWidth)
    height: lineBox + 6 * s + date.implicitHeight

    Timer {
        interval: 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: clock.now = new Date()
    }

    FontMetrics {
        id: fm
        font: time.font
    }
    Text {
        id: time
        y: (clock.lineBox - (fm.ascent + fm.descent)) / 2
        text: Qt.formatTime(clock.now, clock.timeFormat)
        font.family: clock.ui.displayFont
        font.weight: Font.ExtraLight
        font.pixelSize: 132 * clock.s
        font.letterSpacing: -4 * clock.s
        color: clock.ui.slate
    }
    Text {
        id: date
        y: clock.lineBox + 6 * clock.s
        text: Qt.locale().toString(clock.now, clock.dateFormat)
        font.family: clock.ui.font
        font.weight: Font.Medium
        font.pixelSize: 20 * clock.s
        color: clock.ui.slate
    }
}
