// Frosted glass: the part of `backdrop` behind this item, blurred and a bit
// more saturated (CSS: backdrop-filter: blur() saturate(1.3)), with a white
// tint and a thin white border on top. Either a rounded rectangle or the
// power button's hexagon.
// ox/oy: where this item's top-left corner is in the backdrop's coordinates
// (the owner keeps them up to date; for items placed straight on the
// full-screen root they are just x and y).
import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

Item {
    id: glass
    property Ui ui
    property Item backdrop
    property real ox: 0
    property real oy: 0
    property real radius: 0
    property bool hexagon: false
    property color tint: Qt.rgba(1, 1, 1, 0.58)
    property color borderColor: Qt.rgba(1, 1, 1, 0.95)
    property real borderWidth: 1
    property real blurRadius: 30          // CSS px at 1440x900
    readonly property bool blurOn: (ui ? ui.blur : true) && backdrop !== null
    // without blur (blur=false, or nothing to blur) a less see-through tint
    readonly property color shownTint: blurOn || backdrop === null ? tint
        : Qt.rgba(tint.r, tint.g, tint.b, Math.min(1, tint.a + 0.25))
    // blur reaches this far outside the glass (so its edges aren't smeared)
    readonly property real pad: Math.ceil(Math.min(64, blurRadius * 1.6) * (ui ? ui.s : 1))

    ShaderEffectSource {
        id: grab
        visible: false
        sourceItem: glass.blurOn ? glass.backdrop : null
        sourceRect: Qt.rect(glass.ox - glass.pad, glass.oy - glass.pad,
                            glass.width + 2 * glass.pad, glass.height + 2 * glass.pad)
        width: glass.width + 2 * glass.pad
        height: glass.height + 2 * glass.pad
        // half resolution is plenty for something this blurry, and cheaper
        textureSize: Qt.size(Math.max(1, Math.ceil(width / 2)), Math.max(1, Math.ceil(height / 2)))
        live: true
        recursive: false
    }

    Item {
        id: mask
        visible: false
        layer.enabled: true
        x: -glass.pad
        y: -glass.pad
        width: glass.width + 2 * glass.pad
        height: glass.height + 2 * glass.pad
        Rectangle {
            visible: !glass.hexagon
            x: glass.pad
            y: glass.pad
            width: glass.width
            height: glass.height
            radius: glass.radius
            color: "black"
        }
        Shape {
            visible: glass.hexagon
            x: glass.pad
            y: glass.pad
            width: glass.width
            height: glass.height
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: "transparent"
                fillColor: "black"
                PathPolyline { path: glass.hexPoints(glass.width, glass.height) }
            }
        }
    }

    MultiEffect {
        visible: glass.blurOn
        x: -glass.pad
        y: -glass.pad
        width: glass.width + 2 * glass.pad
        height: glass.height + 2 * glass.pad
        source: grab
        autoPaddingEnabled: false
        blurEnabled: true
        blur: 1.0
        blurMax: 64
        blurMultiplier: 0.6
        saturation: 0.3
        maskEnabled: true
        maskSource: mask
    }

    // tint + border
    Rectangle {
        visible: !glass.hexagon
        anchors.fill: parent
        radius: glass.radius
        color: glass.shownTint
        border.color: glass.borderColor
        border.width: glass.borderWidth
    }
    Shape {
        visible: glass.hexagon
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "transparent"
            fillColor: glass.shownTint
            PathPolyline { path: glass.hexPoints(glass.width, glass.height) }
        }
    }

    // CSS: polygon(25% 0, 75% 0, 100% 50%, 75% 100%, 25% 100%, 0 50%)
    function hexPoints(w, h) {
        return [Qt.point(0.25 * w, 0), Qt.point(0.75 * w, 0), Qt.point(w, 0.5 * h),
                Qt.point(0.75 * w, h), Qt.point(0.25 * w, h), Qt.point(0, 0.5 * h),
                Qt.point(0.25 * w, 0)]
    }
}
