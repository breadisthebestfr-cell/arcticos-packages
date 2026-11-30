/*
 * ArcticOS update notifier (arcticos-updates; approved design board
 * "Update notifier", docs/designs/project/Update-Notifier.dc.html).
 *
 * Reads what the daily check found (/var/lib/frost/updates.json, written by
 * frost-check.timer) and the last update's result (last-update.json). It
 * never installs anything by itself (owner, 2026-11-30): only the buttons
 * do, through pkexec (an administrator's password every time).
 * - updates waiting: a tray icon with a pulsing dot; the popup lists them in
 *   plain words with Security / Gaming / Restart tags; Update now / Tonight /
 *   Later. "Later" hides the icon until the list of updates changes.
 * - after an update: "ArcticOS updated" with Restart and Undo update.
 * - nothing waiting: the icon hides in the tray's extra items.
 * Copyright (C) 2026 breadisthebestfr-cell. GPL-3.0-or-later.
 */
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.notification
import org.kde.kworkspace as KWorkspace

PlasmoidItem {
    id: root

    readonly property string helper: "/usr/libexec/arcticos/frost-apply"
    readonly property string readCommand:
        "cat /var/lib/frost/updates.json 2>/dev/null; echo; echo @@@;"
        + " cat /var/lib/frost/last-update.json 2>/dev/null; echo; echo @@@;"
        + " systemctl is-active frost-tonight.timer 2>/dev/null; echo @@@;"
        + " test -e /var/lib/frost/apply.json && echo running; true"

    // what the files say
    property var updates: []
    property bool checkOk: true
    property string checked: ""
    property var last: ({})
    property bool tonight: false
    property bool running: false      // an update is being installed (any way)
    property string waiting: ""       // a button's command waiting for pkexec/the helper
    property bool showAll: false

    readonly property string signature: updates.map(u => u.name + "=" + u.new).join(" ")
    readonly property bool pending: updates.length > 0
    readonly property bool putOff: pending && Plasmoid.configuration.dismissed === signature
    readonly property bool busy: running     // the helper says it is installing

    // the design's colours (Arctic Light)
    readonly property color ink: "#1C2B3A"
    readonly property color slate: "#33485C"
    readonly property color dim: "#48607A"
    readonly property color deepIce: "#1F6FA8"
    readonly property color mist: "#DCEEFA"
    readonly property color frost: "#F3F8FC"
    readonly property color line: "#C4DCEE"

    Plasmoid.icon: "system-software-update"
    Plasmoid.status: busy || tonight || (pending && !putOff)
                     ? PlasmaCore.Types.ActiveStatus : PlasmaCore.Types.PassiveStatus
    toolTipMainText: busy ? "Installing updates…"
                   : pending ? (updates.length === 1 ? "1 update ready" : updates.length + " updates ready")
                   : "ArcticOS is up to date"
    toolTipSubText: tonight ? "Scheduled for 03:00 tonight"
                  : !checkOk ? "Couldn't check for updates (offline?)"
                  : checked ? "Last checked " + niceTime(checked) : ""

    // ---- plain words -------------------------------------------------------
    readonly property var friendly: ({
        "firefox": "Firefox", "mesa": "Graphics drivers", "linux": "Linux kernel",
        "linux-firmware": "Device firmware", "steam": "Steam", "frost": "frost (updates)",
        "plasma-workspace": "Plasma desktop", "kwin": "Window manager", "glibc": "Core system library",
        "systemd": "System startup and services", "pipewire": "Sound", "wireplumber": "Sound",
        "ffmpeg": "Video and audio playback", "mangohud": "Game overlay", "gamescope": "Gamescope",
        "lact": "GPU control", "gamemode": "GameMode", "sddm": "Login screen", "grub": "Boot menu",
        "plymouth": "Boot animation", "vulkan-loader": "Vulkan", "qtbase": "Qt (app toolkit)",
        "flatpak": "Flatpak apps", "discover": "Discover", "dolphin": "Files", "konsole": "Terminal",
        "networkmanager": "Networking", "bluez": "Bluetooth", "openssl": "Encryption library"
    })
    readonly property var groupNames: ({
        "base": "system tools", "core": "ArcticOS core", "desktop": "desktop libraries",
        "frameworks": "KDE libraries", "plasma": "Plasma desktop", "qt": "app toolkit",
        "gtk": "GTK apps", "graphics": "graphics", "audio": "sound", "media": "video and audio",
        "services": "system services", "apps": "apps", "gaming": "gaming", "look": "ArcticOS look",
        "boot": "boot screens", "installer": "installer"
    })
    function title(u) { return friendly[u.name] || u.name }
    function subtitle(u) {
        const what = u.notes || u.description || ""
        return friendly[u.name] ? (what ? what + " · " + u.name : u.name) : what
    }
    function kind(u) {
        const t = u.tags || []
        return t.indexOf("security") >= 0 ? "security" : t.indexOf("gaming") >= 0 ? "gaming"
             : t.indexOf("restart") >= 0 ? "restart" : "other"
    }
    function rank(u) { return {"security": 0, "gaming": 1, "restart": 2, "other": 3}[kind(u)] - (u.notes ? 0.5 : 0) }
    readonly property var sorted: updates.slice().sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name))
    readonly property var shown: showAll || sorted.length <= 4 ? sorted : sorted.slice(0, 3)
    readonly property var rest: showAll || sorted.length <= 4 ? [] : sorted.slice(3)
    function restText() {
        const g = []
        for (const u of rest) {
            const n = groupNames[(u.groups || "").split(" ")[0]] || ""
            if (n && g.indexOf(n) < 0) g.push(n)
        }
        const s = g.slice(0, 3).join(", ")
        return s ? s.charAt(0).toUpperCase() + s.slice(1) : ""
    }
    function megabytes(b) { return b >= 1e9 ? (b / 1e9).toFixed(1) + " GB" : Math.max(1, Math.round(b / 1e6)) + " MB" }
    function niceTime(iso) {
        const d = new Date(iso.replace(/([+-]\d\d)(\d\d)$/, "$1:$2"))
        return isNaN(d) ? iso : d.toLocaleString(Qt.locale(), "ddd d MMM HH:mm")
    }

    // ---- reading the files and running the helper --------------------------
    P5Support.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: (source, data) => {
            disconnectSource(source)
            if (source === root.readCommand) {
                root.parse(data["stdout"] || "")
            } else if (source.indexOf(root.helper) >= 0) {
                // pkexec: 126/127 = the password box was cancelled or refused
                root.waiting = ""
                poll.restart()
                root.refresh()
            }
        }
        function run(cmd) { connectSource(cmd) }
    }
    function refresh() { exec.run(readCommand) }
    function act(what) {
        waiting = what
        // (a unique comment, so the same button works twice)
        exec.run("pkexec " + helper + " " + what + " # " + Date.now())
    }
    function parse(out) {
        const parts = out.split("@@@")
        try {
            const u = JSON.parse(parts[0])
            updates = u.updates || []
            checkOk = u.ok !== false
            checked = u.checked || ""
        } catch (e) { updates = []; checkOk = true; checked = "" }
        let l = {}
        try { l = JSON.parse(parts[1]) } catch (e) {}
        last = l
        tonight = (parts[2] || "").trim() === "active"
        running = (parts[3] || "").trim() === "running"
        // a new update result: tell the user once
        const key = l.when ? l.when + (l.undone ? " undone" : "") : ""
        if (key && key !== Plasmoid.configuration.seenResult) {
            Plasmoid.configuration.seenResult = key
            if (l.undone) undoneNote.sendEvent()
            else if (l.ok) doneNote.sendEvent()
            else failedNote.sendEvent()
        }
    }
    Timer {
        id: poll
        interval: root.busy || root.waiting !== "" ? 3000 : 60000
        running: true; repeat: true; triggeredOnStart: true
        onTriggered: root.refresh()
    }
    KWorkspace.SessionManagement { id: session }

    // ---- notifications ("ArcticOS updated" in the design) ----------------
    Notification {
        id: doneNote
        componentName: "arcticos-updates"
        eventId: "updated"
        title: "ArcticOS updated"
        iconName: "update-none"
        text: (root.last.count === 1 ? "1 update installed." : (root.last.count || 0) + " updates installed.")
              + (root.last.restart ? " Restart to finish the update." : "")
        actions: [
            NotificationAction { label: "Restart"; onActivated: session.requestReboot() },
            NotificationAction { label: "Undo update"; onActivated: root.act("undo") }
        ]
    }
    Notification {
        id: failedNote
        componentName: "arcticos-updates"
        eventId: "failed"
        title: "The update didn't finish"
        iconName: "update-high"
        text: "Your system is as it was before, or can be put back with Undo update. Details: " + (root.last.log || "/var/log/frost")
        actions: [ NotificationAction { label: "Undo update"; onActivated: root.act("undo") } ]
    }
    Notification {
        id: undoneNote
        componentName: "arcticos-updates"
        eventId: "undone"
        title: "Update undone"
        iconName: "edit-undo"
        text: "Restart to finish going back to how things were before the update."
        actions: [ NotificationAction { label: "Restart"; onActivated: session.requestReboot() } ]
    }

    // ---- the tray icon --------------------------------------------------------
    compactRepresentation: MouseArea {
        id: compact
        hoverEnabled: true
        onClicked: root.expanded = !root.expanded
        Accessible.name: root.toolTipMainText
        Accessible.role: Accessible.Button
        Rectangle {
            anchors.centerIn: parent
            width: Math.min(parent.width, parent.height); height: width
            radius: width * 0.28
            color: root.pending && !root.putOff || root.busy ? root.mist : "transparent"
            Image {
                anchors.centerIn: parent
                width: parent.width * 0.62; height: width
                source: Qt.resolvedUrl("../images/download.svg")
                sourceSize: Qt.size(width, height)
                opacity: root.busy ? 0.5 : 1
            }
            QQC2.BusyIndicator {
                anchors.fill: parent
                running: root.busy
                visible: running
            }
            Rectangle {      // the pulsing dot
                visible: root.pending && !root.putOff && !root.busy
                width: Math.max(6, parent.width * 0.27); height: width; radius: width / 2
                anchors { top: parent.top; right: parent.right; margins: parent.width * 0.1 }
                color: "#3A9AD9"
                border { color: "#FFFFFF"; width: 1.5 }
                SequentialAnimation on scale {
                    running: parent.visible; loops: Animation.Infinite
                    NumberAnimation { to: 1.35; duration: 1000; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 1.0; duration: 1000; easing.type: Easing.InOutSine }
                }
            }
        }
    }

    // ---- the popup ---------------------------------------------------------------
    component Pill: Rectangle {
        property alias text: pillText.text
        property color fg: root.slate
        implicitWidth: pillText.implicitWidth + 16; implicitHeight: pillText.implicitHeight + 6
        radius: 8
        Text { id: pillText; anchors.centerIn: parent; color: parent.fg; font { family: "Inter Variable"; pixelSize: 11; weight: Font.DemiBold } }
    }
    component ArcticButton: QQC2.AbstractButton {
        id: btn
        property int style: 0          // 0 = Deep Ice, 1 = outlined, 2 = text only
        implicitHeight: 46
        implicitWidth: label.implicitWidth + 40
        Accessible.name: text
        background: Rectangle {
            radius: 13
            color: btn.style === 0 ? (btn.down ? "#174F78" : root.deepIce) : btn.style === 1 ? "#FFFFFF" : (btn.hovered ? root.frost : "transparent")
            border { width: btn.style === 1 ? 1 : 0; color: root.line }
            opacity: btn.enabled ? 1 : 0.5
        }
        contentItem: Text {
            id: label
            text: btn.text
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            color: btn.style === 0 ? "#FFFFFF" : btn.style === 1 ? root.ink : root.slate
            font { family: "Inter Variable"; pixelSize: 15; weight: btn.style === 2 ? Font.Medium : Font.DemiBold }
        }
    }

    fullRepresentation: Item {
        Layout.preferredWidth: 430
        Layout.preferredHeight: box.implicitHeight
        Layout.minimumWidth: 430
        Layout.minimumHeight: box.implicitHeight

        ColumnLayout {
            id: box
            anchors { left: parent.left; right: parent.right; top: parent.top }
            spacing: 0

            // header
            ColumnLayout {
                Layout.fillWidth: true
                Layout.margins: 22; Layout.topMargin: 20; Layout.bottomMargin: 14
                spacing: 6
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        text: root.busy ? "Installing updates…"
                            : root.pending ? "Updates ready" : "ArcticOS is up to date"
                        color: root.ink
                        font { family: "Outfit"; pixelSize: 24; weight: Font.Normal }
                        Accessible.role: Accessible.Heading
                    }
                    Pill {
                        visible: root.pending && !root.busy
                        text: root.updates.length === 1 ? "1 update" : root.updates.length + " updates"
                        color: root.mist; fg: "#174F78"
                        radius: 10
                    }
                }
                Text {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    color: root.slate
                    font { family: "Inter Variable"; pixelSize: 13 }
                    text: root.busy ? "You can keep using the PC. A snapshot was taken first."
                        : root.tonight ? "Scheduled for 03:00 tonight, if the PC is on."
                        : root.pending ? "About " + root.megabytes(root.updates.reduce((s, u) => s + (u.size || 0), 0))
                                         + " to download · takes a few minutes"
                        : !root.checkOk ? "Couldn't check for updates. ArcticOS tries again later."
                        : root.checked ? "Last checked " + root.niceTime(root.checked) : "Not checked yet"
                }
            }

            // the updates
            ListView {
                id: list
                Layout.fillWidth: true
                Layout.leftMargin: 10; Layout.rightMargin: 10
                Layout.preferredHeight: Math.min(contentHeight, 58 * 6)
                visible: root.pending && !root.busy
                clip: true
                interactive: contentHeight > height
                model: root.shown
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    width: ListView.view.width; height: 58
                    radius: 12
                    color: hover.hovered ? root.frost : "transparent"
                    HoverHandler { id: hover }
                    RowLayout {
                        anchors { fill: parent; leftMargin: 12; rightMargin: 12 }
                        spacing: 12
                        Rectangle {
                            readonly property string k: root.kind(row.modelData)
                            width: 38; height: 38; radius: 10
                            color: k === "security" ? "#FDEDEC" : k === "other" ? root.frost : root.mist
                            Image {
                                anchors.centerIn: parent; width: 20; height: 20
                                sourceSize: Qt.size(20, 20)
                                source: Qt.resolvedUrl("../images/" + ({"security": "shield", "gaming": "gpu", "restart": "chip", "other": "list"})[parent.k] + ".svg")
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Text { Layout.fillWidth: true; elide: Text.ElideRight; text: root.title(row.modelData); color: root.ink; font { family: "Inter Variable"; pixelSize: 14; weight: Font.DemiBold } }
                            Text { Layout.fillWidth: true; elide: Text.ElideRight; text: root.subtitle(row.modelData); color: root.dim; font { family: "Inter Variable"; pixelSize: 12 } }
                        }
                        Pill {
                            readonly property string k: root.kind(row.modelData)
                            visible: k !== "other"
                            text: ({"security": "Security", "gaming": "Gaming", "restart": "Restart"})[k] || ""
                            color: k === "security" ? "#FDEDEC" : k === "restart" ? "#FFF1D6" : root.mist
                            fg: k === "security" ? "#B42318" : k === "restart" ? "#7A4A00" : "#174F78"
                        }
                    }
                }
                footer: Rectangle {
                    visible: root.rest.length > 0
                    width: ListView.view.width; height: visible ? 58 : 0
                    radius: 12
                    color: moreHover.hovered ? root.frost : "transparent"
                    HoverHandler { id: moreHover }
                    RowLayout {
                        anchors { fill: parent; leftMargin: 12; rightMargin: 12 }
                        spacing: 12
                        Rectangle {
                            width: 38; height: 38; radius: 10; color: root.frost
                            Image { anchors.centerIn: parent; width: 20; height: 20; sourceSize: Qt.size(20, 20); source: Qt.resolvedUrl("../images/list.svg") }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Text { text: root.rest.length + " more"; color: root.ink; font { family: "Inter Variable"; pixelSize: 14; weight: Font.DemiBold } }
                            Text { Layout.fillWidth: true; elide: Text.ElideRight; text: root.restText(); color: root.dim; font { family: "Inter Variable"; pixelSize: 12 } }
                        }
                        QQC2.AbstractButton {
                            text: "Show"
                            Accessible.name: "Show all updates"
                            onClicked: root.showAll = true
                            contentItem: Text { text: "Show"; color: "#174F78"; font { family: "Inter Variable"; pixelSize: 12; weight: Font.DemiBold } }
                        }
                    }
                }
            }

            // the snapshot note
            Rectangle {
                visible: (root.pending || root.busy)
                Layout.fillWidth: true
                Layout.leftMargin: 22; Layout.rightMargin: 22; Layout.topMargin: 10
                implicitHeight: note.implicitHeight + 24
                radius: 12
                color: "#EEF7FD"
                RowLayout {
                    id: note
                    anchors { fill: parent; margins: 12; leftMargin: 14; rightMargin: 14 }
                    spacing: 10
                    Image { Layout.alignment: Qt.AlignTop; width: 18; height: 18; sourceSize: Qt.size(18, 18); source: Qt.resolvedUrl("../images/clock.svg") }
                    Text {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        lineHeight: 1.1
                        color: root.ink
                        font { family: "Inter Variable"; pixelSize: 13 }
                        text: "A snapshot is taken first. If anything breaks, you can undo the whole update in one click, even from the boot menu."
                    }
                }
            }

            // the buttons
            RowLayout {
                Layout.fillWidth: true
                Layout.margins: 22; Layout.topMargin: 16; Layout.bottomMargin: 20
                spacing: 10
                visible: !root.busy
                ArcticButton {
                    Layout.fillWidth: true
                    visible: root.pending
                    style: 0
                    text: "Update now"
                    enabled: root.waiting === ""
                    onClicked: root.act("now")
                }
                ArcticButton {
                    visible: root.pending && !root.tonight
                    style: 1
                    text: "Tonight"
                    enabled: root.waiting === ""
                    onClicked: { root.act("tonight"); root.expanded = false }
                }
                ArcticButton {
                    visible: root.tonight
                    style: 1
                    text: "Cancel tonight"
                    enabled: root.waiting === ""
                    onClicked: root.act("cancel")
                }
                ArcticButton {
                    visible: root.pending && !root.tonight
                    style: 2
                    text: "Later"
                    onClicked: { Plasmoid.configuration.dismissed = root.signature; root.expanded = false }
                }
                ArcticButton {
                    visible: !root.pending && !!root.last.snapshot && !root.last.undone
                    Layout.fillWidth: true
                    style: 1
                    text: "Undo last update"
                    enabled: root.waiting === ""
                    onClicked: root.act("undo")
                }
            }
        }
    }
}
