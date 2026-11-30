// The photo, full screen, with a slow "Ken Burns" zoom (scale 1.04 -> 1.12
// and a slight drift over 40 s, then back) and a soft light gradient on top.
import QtQuick

Item {
    id: bg
    property url source
    property bool animate: true
    clip: true

    // 0 -> 1 -> 0, 40 s each way, ease-in-out (CSS: 40s ease-in-out infinite alternate)
    property real t: 0
    SequentialAnimation on t {
        running: bg.animate && photo.status === Image.Ready
        loops: Animation.Infinite
        NumberAnimation { from: 0; to: 1; duration: 40000; easing.type: Easing.InOutSine }
        NumberAnimation { from: 1; to: 0; duration: 40000; easing.type: Easing.InOutSine }
    }

    Image {
        id: photo
        source: bg.source
        asynchronous: true
        cache: false
        smooth: true
        // decode at about the size it's shown (the file is 3840x2560): less
        // memory and a faster start; 1.15 leaves room for the zoom
        sourceSize.width: Math.ceil(Math.max(bg.width, bg.height * 1.5) * 1.15)
        fillMode: Image.Stretch
        // "object-fit: cover; object-position: 50% 35%"
        readonly property real cover: implicitWidth > 0
            ? Math.max(bg.width / implicitWidth, bg.height / implicitHeight) : 1
        width: implicitWidth * cover
        height: implicitHeight * cover
        x: (bg.width - width) * 0.5
        y: (bg.height - height) * 0.35
        opacity: status === Image.Ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
        transform: [
            Translate { x: -0.015 * bg.width * bg.t; y: -0.01 * bg.height * bg.t },
            Scale {
                origin.x: bg.width * 0.5 - photo.x
                origin.y: bg.height * 0.4 - photo.y
                xScale: 1.04 + 0.08 * bg.t
                yScale: xScale
            }
        ]
    }

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(220 / 255, 238 / 255, 250 / 255, 0.55) }
            GradientStop { position: 0.32; color: Qt.rgba(220 / 255, 238 / 255, 250 / 255, 0) }
            GradientStop { position: 0.55; color: Qt.rgba(1, 1, 1, 0) }
            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.55) }
        }
    }
}
