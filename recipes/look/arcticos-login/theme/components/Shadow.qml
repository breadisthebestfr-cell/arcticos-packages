// A soft shadow under a rounded rectangle (CSS box-shadow: 0 <offsetY>
// <blurSize> <shadowColor>), sizes in CSS px at 1440x900.
import QtQuick
import QtQuick.Effects

RectangularShadow {
    property Item target
    property Ui ui
    property real offsetY: 0
    property real blurSize: 20
    property color shadowColor: "#40000000"
    x: target.x
    y: target.y
    width: target.width
    height: target.height
    offset.y: offsetY * ui.s
    // CSS blur radius ~ twice the Gaussian's sigma; RectangularShadow's blur is about the radius
    blur: blurSize * ui.s * 0.5
    color: shadowColor
    cached: true
}
