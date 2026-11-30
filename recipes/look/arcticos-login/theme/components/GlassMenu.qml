// A small frosted menu (the power menu; also the user and session lists).
// items: [{ label, icon, strong, checked }, { separator: true }, ...]
// Keyboard: Up/Down (or Tab) move, Enter/Space choose, Esc closes.
pragma ComponentBehavior: Bound
import QtQuick

FocusScope {
    id: menu
    property Ui ui
    property Item backdrop
    property real ox: x
    property real oy: y
    property var items: []
    property real menuWidth: 196 * ui.s
    property int preferredIndex: 0
    property int currentIndex: -1
    property bool opened: false
    // the focus ring only when the keyboard is used
    property bool keyNav: false
    signal activated(int index)
    signal closedByUser()

    readonly property real s: ui.s
    width: menuWidth
    height: col.implicitHeight + 16 * s
    visible: opacity > 0
    opacity: opened ? 1 : 0
    scale: opened ? 1 : 0.96
    Behavior on opacity { NumberAnimation { duration: menu.ui.quick; easing.type: Easing.OutCubic } }
    Behavior on scale { NumberAnimation { duration: menu.ui.quick; easing.type: Easing.OutCubic } }

    function openMenu(viaKeyboard) {
        keyNav = viaKeyboard === true
        currentIndex = (preferredIndex >= 0 && preferredIndex < items.length && !items[preferredIndex].separator)
            ? preferredIndex : nextIndex(-1, 1)
        opened = true
        forceActiveFocus()
    }
    function close() {
        if (!opened) return
        opened = false
    }
    function nextIndex(from, step) {
        var n = items.length
        for (let k = 1; k <= n; k++) {
            const i = ((from + step * k) % n + n) % n
            if (!items[i].separator) return i
        }
        return -1
    }

    Keys.onUpPressed: { keyNav = true; currentIndex = nextIndex(currentIndex, -1) }
    Keys.onDownPressed: { keyNav = true; currentIndex = nextIndex(currentIndex, 1) }
    Keys.onTabPressed: { keyNav = true; currentIndex = nextIndex(currentIndex, 1) }
    Keys.onBacktabPressed: { keyNav = true; currentIndex = nextIndex(currentIndex, -1) }
    Keys.onReturnPressed: if (currentIndex >= 0) activated(currentIndex)
    Keys.onEnterPressed: if (currentIndex >= 0) activated(currentIndex)
    Keys.onSpacePressed: if (currentIndex >= 0) activated(currentIndex)
    Keys.onEscapePressed: { close(); closedByUser() }

    // soft blue shadow (CSS: 0 20px 50px rgba(23,79,120,0.22))
    Shadow {
        target: glass
        ui: menu.ui
        offsetY: 20
        blurSize: 50
        shadowColor: Qt.rgba(23 / 255, 79 / 255, 120 / 255, 0.22)
        radius: glass.radius
    }

    Glass {
        id: glass
        anchors.fill: parent
        ui: menu.ui
        backdrop: menu.backdrop
        // the glass shows what's behind the menu where it ends up (not
        // where the opening animation has it)
        ox: menu.ox
        oy: menu.oy
        radius: 20 * menu.s
        blurRadius: 26
        tint: Qt.rgba(1, 1, 1, 0.66)
    }

    Column {
        id: col
        x: 8 * menu.s
        y: 8 * menu.s
        width: menu.width - 16 * menu.s
        spacing: 2 * menu.s

        Repeater {
            model: menu.items
            delegate: Item {
                id: row
                required property var modelData
                required property int index
                width: col.width
                height: modelData.separator ? 9 * menu.s : 44 * menu.s
                readonly property bool current: menu.currentIndex === index

                Rectangle {
                    visible: row.modelData.separator === true
                    anchors.verticalCenter: parent.verticalCenter
                    x: 10 * menu.s
                    width: parent.width - 20 * menu.s
                    height: Math.max(1, menu.s)
                    color: Qt.rgba(31 / 255, 111 / 255, 168 / 255, 0.15)
                }

                Rectangle {
                    visible: !row.modelData.separator
                    anchors.fill: parent
                    radius: 13 * menu.s
                    color: row.current ? Qt.rgba(31 / 255, 111 / 255, 168 / 255, area.pressed ? 0.18 : 0.10)
                                       : "transparent"
                    Behavior on color { ColorAnimation { duration: menu.ui.quick } }
                    // keyboard focus ring
                    border.width: row.current && menu.activeFocus && menu.keyNav ? 1.5 * menu.s : 0
                    border.color: Qt.rgba(31 / 255, 111 / 255, 168 / 255, 0.45)

                    Row {
                        anchors.verticalCenter: parent.verticalCenter
                        x: 12 * menu.s
                        spacing: 12 * menu.s
                        Icon {
                            visible: !!row.modelData.icon
                            anchors.verticalCenter: parent.verticalCenter
                            name: row.modelData.icon || ""
                            size: 18 * menu.s
                            stroke: row.modelData.strong ? 1.9 : 1.8
                            color: row.modelData.strong ? menu.ui.icePressed : menu.ui.ice
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: row.modelData.label || ""
                            font.family: menu.ui.font
                            font.pixelSize: 14 * menu.s
                            font.weight: row.modelData.strong || row.modelData.checked ? Font.DemiBold : Font.Medium
                            color: row.modelData.strong ? menu.ui.icePressed : menu.ui.slate
                            elide: Text.ElideRight
                            width: Math.min(implicitWidth, col.width - 70 * menu.s)
                        }
                    }
                    Icon {
                        visible: row.modelData.checked === true
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.right: parent.right
                        anchors.rightMargin: 12 * menu.s
                        name: "check"
                        size: 16 * menu.s
                        stroke: 2
                        color: menu.ui.ice
                    }
                    MouseArea {
                        id: area
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onEntered: { menu.keyNav = false; menu.currentIndex = row.index }
                        onClicked: menu.activated(row.index)
                    }
                }
            }
        }
    }
}
