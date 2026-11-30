// A line icon drawn from SVG path data (24x24 grid, round caps), so it stays
// sharp at any size. The paths are the ones in the approved design.
import QtQuick
import QtQuick.Shapes

Item {
    id: icon
    property string name
    property real size: 24
    property color color: "#1C2B3A"
    property real stroke: 1.8
    width: size
    height: size

    readonly property var paths: ({
        "person": "M16 8A4 4 0 1 1 8 8A4 4 0 1 1 16 8M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6",
        "keyboard": "M5.5 6H18.5A2.5 2.5 0 0 1 21 8.5V15.5A2.5 2.5 0 0 1 18.5 18H5.5A2.5 2.5 0 0 1 3 15.5V8.5A2.5 2.5 0 0 1 5.5 6ZM7 10h.01M11 10h.01M15 10h.01M8 14h8",
        "arrow": "M5 12h14M13 6l6 6-6 6",
        "moon": "M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z",
        "restart": "M20 12a8 8 0 1 1-2.3-5.6M20 4v4h-4",
        "power": "M12 3v8M6.3 6.8a8 8 0 1 0 11.4 0",
        "chevron": "M7 10l5 5 5-5",
        "check": "M5 12.5l4.5 4.5L19 7.5",
        "lock": "M7 11V8a5 5 0 0 1 10 0v3M6.5 11h11A1.5 1.5 0 0 1 19 12.5v6A1.5 1.5 0 0 1 17.5 20h-11A1.5 1.5 0 0 1 5 18.5v-6A1.5 1.5 0 0 1 6.5 11Z"
    })

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            scale: Qt.size(icon.size / 24, icon.size / 24)
            strokeColor: icon.color
            strokeWidth: icon.stroke * icon.size / 24
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: icon.paths[icon.name] || "" }
        }
    }
}
