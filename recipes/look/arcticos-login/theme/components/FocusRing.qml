// A Deep Ice outline around `target` while it has keyboard focus.
import QtQuick

Rectangle {
    property Item target
    property Ui ui
    visible: target.activeFocus
    x: -4 * ui.s
    y: -3 * ui.s
    width: target.width + 8 * ui.s
    height: target.height + 6 * ui.s
    radius: 8 * ui.s
    color: "transparent"
    border.width: 1.5 * ui.s
    border.color: ui.ice
}
