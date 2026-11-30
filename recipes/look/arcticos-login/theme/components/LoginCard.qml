// The frosted glass login card, bottom-centre: avatar, user name (a list to
// switch users when there is more than one), session (click to choose),
// keyboard layout pill, password field and the Deep Ice login button.
// Enter logs in; a wrong password shakes the card gently and says so;
// Caps Lock gets a warning.
pragma ComponentBehavior: Bound
import QtQuick
import QtQml
import QtQuick.Effects

FocusScope {
    id: card
    objectName: "loginCard"
    property Ui ui
    property Item backdrop
    property string layoutFallback: "US"
    signal menuClosed()

    readonly property real s: ui.s
    width: 420 * s
    height: content.implicitHeight + 56 * s

    // ---- what SDDM tells us ----
    readonly property bool haveSddm: typeof sddm !== "undefined" && sddm !== null
    property int userIndex: (typeof userModel !== "undefined" && userModel) ? Math.max(0, userModel.lastIndex) : 0
    property int sessionIndex: (typeof sessionModel !== "undefined" && sessionModel) ? Math.max(0, sessionModel.lastIndex) : 0
    readonly property var user: users.count > 0 && userIndex < users.count ? users.objectAt(userIndex) : null
    readonly property var session: sessions.count > 0 && sessionIndex < sessions.count ? sessions.objectAt(sessionIndex) : null
    readonly property string userName: user ? user.name : nameInput.text
    property bool busy: false
    property string message: ""
    property bool messageIsError: false
    property bool capsGuess: false
    readonly property bool capsOn: (typeof keyboard !== "undefined" && keyboard && keyboard.capsLock) || capsGuess

    Instantiator {
        id: users
        model: typeof userModel !== "undefined" ? userModel : null
        delegate: QtObject {
            required property string name
            required property string realName
            required property string icon
        }
    }
    Instantiator {
        id: sessions
        model: typeof sessionModel !== "undefined" ? sessionModel : null
        delegate: QtObject {
            required property string name
        }
    }

    // one user's / session's details (from the Instantiators above)
    function entry(list, i) { return list.objectAt(i) }

    function focusPassword() {
        if (user) password.forceActiveFocus()
        else nameInput.forceActiveFocus()
    }
    function login() {
        if (busy || !haveSddm || userName === "") return
        busy = true
        message = ""
        sddm.login(userName, password.text, sessionIndex)
    }
    function say(text, isError) {
        message = text
        messageIsError = isError
        messageTimer.restart()
    }

    Connections {
        target: card.haveSddm ? sddm : null
        function onLoginFailed() {
            card.busy = false
            password.text = ""
            card.say(qsTr("Wrong password"), true)
            shake.restart()
            password.forceActiveFocus()
        }
        function onLoginSucceeded() {
            card.message = ""
        }
        function onInformationMessage(text) {
            card.say(text, false)
        }
    }
    Timer {
        id: messageTimer
        interval: 6000
        onTriggered: card.message = ""
    }

    // a gentle shake (moves the card, glass and all)
    property real shakeX: 0
    anchors.horizontalCenterOffset: shakeX
    SequentialAnimation {
        id: shake
        NumberAnimation { target: card; property: "shakeX"; to: -10 * card.s; duration: 60; easing.type: Easing.OutCubic }
        NumberAnimation { target: card; property: "shakeX"; to: 8 * card.s; duration: 90; easing.type: Easing.InOutSine }
        NumberAnimation { target: card; property: "shakeX"; to: -5 * card.s; duration: 80; easing.type: Easing.InOutSine }
        NumberAnimation { target: card; property: "shakeX"; to: 2 * card.s; duration: 70; easing.type: Easing.InOutSine }
        NumberAnimation { target: card; property: "shakeX"; to: 0; duration: 60; easing.type: Easing.OutCubic }
    }

    Behavior on height { NumberAnimation { duration: card.ui.quick; easing.type: Easing.OutCubic } }

    // CSS: 0 30px 70px rgba(23,79,120,0.25)
    Shadow {
        target: glass
        ui: card.ui
        offsetY: 30
        blurSize: 70
        shadowColor: Qt.rgba(23 / 255, 79 / 255, 120 / 255, 0.25)
        radius: glass.radius
    }
    Glass {
        id: glass
        anchors.fill: parent
        ui: card.ui
        backdrop: card.backdrop
        ox: card.x
        oy: card.y
        radius: 26 * card.s
        blurRadius: 30
        tint: Qt.rgba(1, 1, 1, 0.58)
    }

    Column {
        id: content
        x: 30 * card.s
        y: 28 * card.s
        width: card.width - 60 * card.s
        spacing: 14 * card.s

        // ---- avatar, name, session, keyboard layout ----
        Row {
            spacing: 14 * card.s
            width: parent.width

            Item {
                id: avatar
                width: 60 * card.s
                height: width
                // CSS: 0 4px 14px rgba(31,111,168,0.2)
                Shadow {
                    target: circle
                    ui: card.ui
                    offsetY: 4
                    blurSize: 14
                    shadowColor: Qt.rgba(31 / 255, 111 / 255, 168 / 255, 0.2)
                    radius: circle.radius
                }
                Rectangle {
                    id: circle
                    anchors.fill: parent
                    radius: width / 2
                    color: "#FFFFFF"
                }
                // the user's own picture, if there is one (SDDM's generic
                // .face.icon doesn't count: then the person glyph is shown)
                readonly property string iconUrl: card.user && card.user.icon
                    && !/\/faces\/\.face\.icon$/.test(card.user.icon) ? card.user.icon : ""
                Image {
                    id: face
                    anchors.fill: parent
                    source: avatar.iconUrl
                    sourceSize.width: width * 2
                    sourceSize.height: height * 2
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    smooth: true
                    visible: false
                }
                Rectangle {
                    id: faceMask
                    anchors.fill: parent
                    radius: width / 2
                    visible: false
                    layer.enabled: true
                }
                MultiEffect {
                    anchors.fill: parent
                    visible: face.status === Image.Ready
                    source: face
                    maskEnabled: true
                    maskSource: faceMask
                }
                Icon {
                    visible: face.status !== Image.Ready
                    anchors.centerIn: parent
                    name: "person"
                    size: 30 * card.s
                    stroke: 1.6
                    color: card.ui.ice
                }
            }

            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2 * card.s
                width: parent.width - avatar.width - parent.spacing

                // the user (a list to choose from when there are several)
                Item {
                    id: nameButton
                    width: Math.min(parent.width, nameRow.implicitWidth + 4 * card.s)
                    height: nameRow.implicitHeight
                    visible: card.user !== null
                    readonly property bool many: users.count > 1
                    activeFocusOnTab: many
                    Accessible.role: Accessible.Button
                    Accessible.name: qsTr("User: %1").arg(nameText.text)
                    Keys.onReturnPressed: openUsers(true)
                    Keys.onEnterPressed: openUsers(true)
                    Keys.onSpacePressed: openUsers(true)
                    Keys.onDownPressed: openUsers(true)
                    function openUsers(kb) { if (many) userMenu.openMenu(kb) }
                    FocusRing { target: nameButton; ui: card.ui }
                    Row {
                        id: nameRow
                        spacing: 4 * card.s
                        Text {
                            id: nameText
                            text: card.user ? (card.user.realName !== "" ? card.user.realName : card.user.name) : ""
                            font.family: card.ui.font
                            font.weight: Font.DemiBold
                            font.pixelSize: 20 * card.s
                            color: nameArea.containsMouse && nameButton.many ? card.ui.ice : card.ui.slate
                            elide: Text.ElideRight
                            width: Math.min(implicitWidth, content.width - 100 * card.s)
                        }
                        Icon {
                            visible: nameButton.many
                            anchors.verticalCenter: parent.verticalCenter
                            name: "chevron"
                            size: 16 * card.s
                            stroke: 2
                            color: card.ui.slate2
                        }
                    }
                    MouseArea {
                        id: nameArea
                        anchors.fill: parent
                        enabled: nameButton.many
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: nameButton.openUsers(false)
                    }
                }
                // no user list from SDDM: type the user name
                Rectangle {
                    visible: card.user === null
                    width: parent.width
                    height: 34 * card.s
                    radius: 11 * card.s
                    color: Qt.rgba(1, 1, 1, 0.88)
                    border.width: nameInput.activeFocus ? 1.5 * card.s : 1
                    border.color: nameInput.activeFocus ? Qt.rgba(31 / 255, 111 / 255, 168 / 255, 0.55) : Qt.rgba(1, 1, 1, 0.95)
                    TextInput {
                        id: nameInput
                        anchors.fill: parent
                        anchors.leftMargin: 12 * card.s
                        anchors.rightMargin: 12 * card.s
                        verticalAlignment: TextInput.AlignVCenter
                        font.family: card.ui.font
                        font.pixelSize: 16 * card.s
                        color: card.ui.slate
                        clip: true
                        activeFocusOnTab: card.user === null
                        KeyNavigation.tab: password
                        Keys.onReturnPressed: password.forceActiveFocus()
                        Keys.onEnterPressed: password.forceActiveFocus()
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            visible: nameInput.text === ""
                            text: qsTr("User name")
                            font: nameInput.font
                            color: "#6B7F92"
                        }
                    }
                }

                Row {
                    spacing: 8 * card.s
                    height: 24 * card.s

                    // the session ("Plasma (Wayland)"), click to choose another
                    Item {
                        id: sessionButton
                        anchors.verticalCenter: parent.verticalCenter
                        width: sessionText.implicitWidth
                        height: sessionText.implicitHeight + 4 * card.s
                        readonly property bool many: sessions.count > 1
                        activeFocusOnTab: many
                        Accessible.role: Accessible.Button
                        Accessible.name: qsTr("Session: %1").arg(sessionText.text)
                        Keys.onReturnPressed: openSessions(true)
                        Keys.onEnterPressed: openSessions(true)
                        Keys.onSpacePressed: openSessions(true)
                        Keys.onDownPressed: openSessions(true)
                        function openSessions(kb) { if (many) sessionMenu.openMenu(kb) }
                        FocusRing { target: sessionButton; ui: card.ui }
                        Text {
                            id: sessionText
                            anchors.verticalCenter: parent.verticalCenter
                            text: card.session ? card.session.name : ""
                            font.family: card.ui.font
                            font.pixelSize: 13 * card.s
                            color: sessionArea.containsMouse && sessionButton.many ? card.ui.ice : card.ui.slate2
                            font.underline: sessionArea.containsMouse && sessionButton.many
                        }
                        MouseArea {
                            id: sessionArea
                            anchors.fill: parent
                            enabled: sessionButton.many
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: sessionButton.openSessions(false)
                        }
                    }

                    // keyboard layout pill (switches layouts when SDDM offers several)
                    Rectangle {
                        id: pill
                        anchors.verticalCenter: parent.verticalCenter
                        readonly property var layouts: (typeof keyboard !== "undefined" && keyboard && keyboard.layouts) ? keyboard.layouts : []
                        readonly property bool canSwitch: layouts.length > 1
                        readonly property string label: layouts.length > 0 && keyboard.currentLayout >= 0
                            && keyboard.currentLayout < layouts.length
                            ? layouts[keyboard.currentLayout].shortName.toUpperCase() : card.layoutFallback
                        height: 24 * card.s
                        width: pillRow.implicitWidth + 18 * card.s
                        radius: 12 * card.s
                        color: pillArea.containsMouse && canSwitch ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.75)
                        border.width: pill.activeFocus ? 1.5 * card.s : 1
                        border.color: pill.activeFocus ? card.ui.ice : Qt.rgba(31 / 255, 111 / 255, 168 / 255, 0.25)
                        activeFocusOnTab: canSwitch
                        Accessible.role: Accessible.Button
                        Accessible.name: qsTr("Keyboard layout: %1").arg(label)
                        function next() {
                            if (canSwitch) keyboard.currentLayout = (keyboard.currentLayout + 1) % layouts.length
                        }
                        Keys.onReturnPressed: next()
                        Keys.onEnterPressed: next()
                        Keys.onSpacePressed: next()
                        Row {
                            id: pillRow
                            anchors.centerIn: parent
                            spacing: 5 * card.s
                            Icon {
                                anchors.verticalCenter: parent.verticalCenter
                                name: "keyboard"
                                size: 13 * card.s
                                color: card.ui.icePressed
                            }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: pill.label
                                font.family: card.ui.font
                                font.weight: Font.DemiBold
                                font.pixelSize: 11 * card.s
                                font.letterSpacing: 0.4 * card.s
                                color: card.ui.icePressed
                            }
                        }
                        MouseArea {
                            id: pillArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: pill.canSwitch ? Qt.PointingHandCursor : Qt.ArrowCursor
                            onClicked: pill.next()
                        }
                    }
                }
            }
        }

        // ---- password + login button ----
        Row {
            width: parent.width
            spacing: 8 * card.s

            Rectangle {
                id: field
                width: parent.width - loginButton.width - parent.spacing
                height: 50 * card.s
                radius: 15 * card.s
                color: Qt.rgba(1, 1, 1, 0.88)
                border.width: password.activeFocus ? 1.5 * card.s : 1
                border.color: password.activeFocus ? Qt.rgba(31 / 255, 111 / 255, 168 / 255, 0.55) : Qt.rgba(1, 1, 1, 0.95)
                Behavior on border.color { ColorAnimation { duration: card.ui.quick } }

                TextInput {
                    id: password
                    anchors.fill: parent
                    anchors.leftMargin: 18 * card.s
                    anchors.rightMargin: (card.capsOn ? 40 : 18) * card.s
                    verticalAlignment: TextInput.AlignVCenter
                    echoMode: TextInput.Password
                    passwordCharacter: "•"
                    passwordMaskDelay: 0
                    font.family: card.ui.font
                    font.pixelSize: 16 * card.s
                    font.letterSpacing: echoMode === TextInput.Password && text !== "" ? 2 * card.s : 0
                    color: card.ui.slate
                    selectionColor: card.ui.ice
                    selectedTextColor: "#FFFFFF"
                    clip: true
                    focus: true
                    activeFocusOnTab: true
                    enabled: !card.busy
                    Accessible.role: Accessible.EditableText
                    Accessible.name: qsTr("Password")
                    Accessible.passwordEdit: true
                    Keys.onReturnPressed: card.login()
                    Keys.onEnterPressed: card.login()
                    Keys.onEscapePressed: text = ""
                    // Caps Lock: SDDM's Wayland greeter can't report it, so
                    // it's also worked out from what the keys type
                    Keys.onPressed: function (event) {
                        if (event.key === Qt.Key_CapsLock) {
                            card.capsGuess = !card.capsGuess
                        } else if (event.text.length === 1) {
                            const t = event.text, up = t !== t.toLowerCase(), low = t !== t.toUpperCase()
                            if (up || low)
                                card.capsGuess = up !== ((event.modifiers & Qt.ShiftModifier) !== 0)
                        }
                        event.accepted = false
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: password.text === "" && !password.inputMethodComposing
                        text: qsTr("Password")
                        font.family: card.ui.font
                        font.pixelSize: 16 * card.s
                        color: "#6B7F92"
                    }
                }
                // Caps Lock sign inside the field
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.right: parent.right
                    anchors.rightMargin: 14 * card.s
                    text: "⇪"
                    font.family: card.ui.font
                    font.pixelSize: 18 * card.s
                    color: card.ui.warning
                    opacity: card.capsOn ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: card.ui.quick } }
                }
            }

            Item {
                id: loginButton
                width: 50 * card.s
                height: 50 * card.s
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: qsTr("Log in")
                Keys.onReturnPressed: card.login()
                Keys.onEnterPressed: card.login()
                Keys.onSpacePressed: card.login()
                // CSS: 0 6px 16px rgba(31,111,168,0.35)
                Shadow {
                    target: btnFace
                    ui: card.ui
                    offsetY: 6
                    blurSize: 16
                    shadowColor: Qt.rgba(31 / 255, 111 / 255, 168 / 255, 0.35)
                    radius: btnFace.radius
                }
                Rectangle {
                    id: btnFace
                    anchors.fill: parent
                    radius: 15 * card.s
                    color: btnArea.pressed || card.busy ? card.ui.icePressed
                         : btnArea.containsMouse ? "#1A5F92" : card.ui.ice
                    Behavior on color { ColorAnimation { duration: card.ui.quick } }
                    border.width: loginButton.activeFocus ? 2 * card.s : 0
                    border.color: "#FFFFFF"
                }
                Icon {
                    anchors.centerIn: parent
                    name: "arrow"
                    size: 22 * card.s
                    stroke: 2
                    color: "#FFFFFF"
                    opacity: card.busy ? 0.6 : 1
                }
                MouseArea {
                    id: btnArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: card.login()
                }
            }
        }

        // ---- message line: wrong password / Caps Lock / SDDM's messages ----
        Item {
            id: messageLine
            width: parent.width
            readonly property string shown: card.message !== "" ? card.message
                : card.capsOn ? qsTr("Caps Lock is on") : ""
            readonly property color tone: card.message !== "" ? (card.messageIsError ? card.ui.error : card.ui.slate2)
                : card.ui.warning
            height: shown !== "" ? messageText.implicitHeight : 0
            visible: height > 0
            opacity: shown !== "" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: card.ui.quick } }
            Text {
                id: messageText
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: messageLine.shown
                font.family: card.ui.font
                font.weight: Font.Medium
                font.pixelSize: 13 * card.s
                color: messageLine.tone
                wrapMode: Text.Wrap
            }
        }
    }

    // the user and session lists open above the card
    GlassMenu {
        id: userMenu
        ui: card.ui
        backdrop: card.backdrop
        menuWidth: 260 * card.s
        x: 30 * card.s
        y: -height - 10 * card.s
        ox: card.x + x
        oy: card.y + y
        transformOrigin: Item.Bottom
        items: {
            let l = []
            for (let i = 0; i < users.count; i++) {
                const u = card.entry(users, i)
                if (u) l.push({ label: u.realName !== "" ? u.realName : u.name, icon: "person", checked: i === card.userIndex })
            }
            return l
        }
        preferredIndex: card.userIndex
        onActivated: function (index) {
            card.userIndex = index
            password.text = ""
            card.message = ""
            close()
            card.menuClosed()
        }
        onClosedByUser: card.menuClosed()
    }
    GlassMenu {
        id: sessionMenu
        ui: card.ui
        backdrop: card.backdrop
        menuWidth: 260 * card.s
        x: 104 * card.s
        y: -height - 10 * card.s
        ox: card.x + x
        oy: card.y + y
        transformOrigin: Item.Bottom
        items: {
            let l = []
            for (let i = 0; i < sessions.count; i++) {
                const o = card.entry(sessions, i)
                if (o) l.push({ label: o.name, checked: i === card.sessionIndex })
            }
            return l
        }
        preferredIndex: card.sessionIndex
        onActivated: function (index) {
            card.sessionIndex = index
            close()
            card.menuClosed()
        }
        onClosedByUser: card.menuClosed()
    }
    readonly property bool menuOpen: userMenu.opened || sessionMenu.opened
    function closeMenus() {
        if (!menuOpen) return
        userMenu.close()
        sessionMenu.close()
        card.menuClosed()
    }
}
