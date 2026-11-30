// The hexagon power button, bottom-right. Deep Ice with a white icon while
// its menu is open. Keyboard: Tab to it, Enter/Space opens the menu.
import QtQuick

Item {
    id: btn
    property Ui ui
    property Item backdrop
    property bool open: false
    signal clicked()
    property bool viaKeyboard: false
    readonly property real s: ui.s
    width: 54 * s
    height: 48 * s
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: qsTr("Power options")

    function press(kb) { viaKeyboard = kb; clicked() }
    Keys.onReturnPressed: press(true)
    Keys.onEnterPressed: press(true)
    Keys.onSpacePressed: press(true)
    Keys.onUpPressed: if (!open) press(true)

    // white edge (the outer hexagon) ...
    Glass {
        anchors.fill: parent
        ui: btn.ui
        backdrop: null
        hexagon: true
        tint: btn.activeFocus && !btn.open ? btn.ui.ice : Qt.rgba(1, 1, 1, 0.95)
    }
    // ... and the frosted inside, 1.5 px in
    Glass {
        id: inner
        x: 1.5 * btn.s
        y: 1.5 * btn.s
        width: parent.width - 3 * btn.s
        height: parent.height - 3 * btn.s
        ui: btn.ui
        backdrop: btn.backdrop
        ox: btn.x + x
        oy: btn.y + y
        hexagon: true
        blurRadius: 16
        tint: btn.open ? btn.ui.ice
              : area.pressed ? Qt.rgba(1, 1, 1, 0.95)
              : area.containsMouse ? Qt.rgba(1, 1, 1, 0.86) : Qt.rgba(1, 1, 1, 0.72)
        Behavior on tint { ColorAnimation { duration: btn.ui.quick; easing.type: Easing.OutCubic } }
    }
    Icon {
        anchors.centerIn: parent
        name: "power"
        size: 20 * btn.s
        stroke: 1.9
        color: btn.open ? "#FFFFFF" : btn.ui.slate
        Behavior on color { ColorAnimation { duration: btn.ui.quick } }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: btn.press(false)
    }
}
