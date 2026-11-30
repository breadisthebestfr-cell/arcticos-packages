// ArcticOS login screen "Glacier Glass" (approved design: Login A2 on the
// design canvas, docs/designs/project/Login-A2.dc.html; docs/06-aesthetics.md).
// SDDM (sddm-greeter-qt6) gives this file: sddm, userModel, sessionModel,
// keyboard, config (theme.conf), primaryScreen.
// Everything is drawn for 1440x900 and scaled with the screen (look.s), so the
// same layout works from a 1280x800 VM up to 4K.
import QtQuick
import "components"

Rectangle {
    id: root
    width: 1440
    height: 900
    color: "#DCEEFA"

    function cfg(key, def) {
        var v = (typeof config !== "undefined" && config) ? config[key] : undefined
        // SDDM reads theme.conf with QSettings, which turns an unquoted value
        // with a comma into a list ("dddd, d MMMM" came out as just "29")
        if (Array.isArray(v) || (v && typeof v === "object" && v.length !== undefined)) v = Array.prototype.join.call(v, ", ")
        return (v === undefined || v === null || v === "") ? def : v
    }
    function cfgBool(key, def) {
        var v = cfg(key, def)
        return v === true || String(v).toLowerCase() === "true"
    }

    Ui {
        id: look
        s: Math.max(0.5, Math.min(root.width / 1440, root.height / 900))
        font: root.cfg("font", "Inter Variable")
        displayFont: root.cfg("displayFont", "Outfit")
        motion: root.cfgBool("animations", true)
        blur: root.cfgBool("blur", true)
    }

    // what the glass blurs: the photo and its light gradient
    Item {
        id: scene
        anchors.fill: parent
        Background {
            anchors.fill: parent
            source: root.cfg("background", "/usr/share/wallpapers/ArcticOS-Rainier/contents/images/3840x2560.jpg")
            animate: look.motion
        }
    }

    Snow {
        anchors.fill: parent
        ui: look
        running: look.motion && root.cfgBool("snow", true)
    }

    Clock {
        x: 64 * look.s
        y: 56 * look.s
        ui: look
        timeFormat: root.cfg("clockFormat", "HH:mm")
        dateFormat: root.cfg("dateFormat", "dddd, d MMMM")
    }

    Brand {
        anchors.right: parent.right
        anchors.rightMargin: 64 * look.s
        y: 64 * look.s
        ui: look
        logoDir: root.cfg("logoDir", "/usr/share/arcticos/logo")
    }

    LoginCard {
        id: card
        ui: look
        backdrop: scene
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 96 * look.s
        layoutFallback: root.cfg("keyboardLayout", "US")
        onMenuClosed: card.focusPassword()
    }

    PowerButton {
        id: power
        ui: look
        backdrop: scene
        anchors.right: parent.right
        anchors.rightMargin: 28 * look.s
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 26 * look.s
        open: powerMenu.opened
        onClicked: powerMenu.opened ? powerMenu.close() : powerMenu.openMenu(power.viaKeyboard)
    }

    GlassMenu {
        id: powerMenu
        ui: look
        backdrop: scene
        menuWidth: 196 * look.s
        anchors.right: parent.right
        anchors.rightMargin: 28 * look.s
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 92 * look.s
        ox: x
        oy: y
        transformOrigin: Item.BottomRight
        readonly property bool canSleep: typeof sddm !== "undefined" && sddm.canSuspend
        readonly property bool canRestart: typeof sddm !== "undefined" && sddm.canReboot
        readonly property bool canShutDown: typeof sddm !== "undefined" && sddm.canPowerOff
        items: {
            var l = []
            if (canSleep) l.push({ label: qsTr("Sleep"), icon: "moon", action: "sleep" })
            if (canRestart) l.push({ label: qsTr("Restart"), icon: "restart", action: "restart" })
            if (canShutDown) {
                if (l.length > 0) l.push({ separator: true })
                l.push({ label: qsTr("Shut down"), icon: "power", action: "shutdown", strong: true })
            }
            return l
        }
        preferredIndex: items.length - 1
        onActivated: function (index) {
            var a = items[index].action
            close()
            if (a === "sleep") sddm.suspend()
            else if (a === "restart") sddm.reboot()
            else if (a === "shutdown") sddm.powerOff()
        }
        onClosedByUser: power.forceActiveFocus()
    }

    // a click anywhere else closes an open menu (clicks on the menus' own
    // items are taken by those items and never get here)
    TapHandler {
        enabled: powerMenu.opened || card.menuOpen
        onTapped: {
            powerMenu.close()
            card.closeMenus()
        }
    }

    Component.onCompleted: card.focusPassword()
}
