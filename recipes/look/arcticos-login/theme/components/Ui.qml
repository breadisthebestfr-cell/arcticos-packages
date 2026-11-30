// Sizes, fonts, colours and timings shared by every part of the login screen.
import QtQuick

QtObject {
    // 1 at 1440x900 (the design's size); everything is drawn at 1440x900 * s
    property real s: 1
    property string font: "Inter Variable"
    property string displayFont: "Outfit"
    property bool motion: true
    property bool blur: true
    // palette (docs/06)
    readonly property color slate: "#1C2B3A"
    readonly property color slate2: "#33485C"
    readonly property color ice: "#1F6FA8"
    readonly property color icePressed: "#174F78"
    readonly property color error: "#B42318"
    readonly property color warning: "#9A5B00"
    // motion: 200-400 ms, ease-out
    readonly property int quick: 200
    readonly property int slow: 380
}
