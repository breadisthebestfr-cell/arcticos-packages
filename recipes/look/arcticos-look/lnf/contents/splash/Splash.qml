// ArcticOS session splash (between the login and the desktop): the desktop
// photo with the logo and a thin Deep Ice progress line. A simple first
// version; the animated one that continues the login animation is L4.
import QtQuick

Rectangle {
    id: root
    color: "#F3F8FC"
    property int stage

    Image {
        anchors.fill: parent
        source: "file:///usr/share/wallpapers/ArcticOS-Tatra/contents/images/3840x2160.jpg"
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        sourceSize.width: 1920
    }
    Rectangle {   // the same light veil as the login screen
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#8CDCEEFA" }
            GradientStop { position: 0.4; color: "#00DCEEFA" }
            GradientStop { position: 1.0; color: "#8CFFFFFF" }
        }
    }
    Item {
        id: content
        anchors.fill: parent
        opacity: 0
        Image {
            id: logo
            anchors.centerIn: parent
            source: "file:///usr/share/arcticos/logo/arcticos-logo-256.png"
            width: Math.round(root.height * 0.14); height: width
            smooth: true; mipmap: true
        }
        Rectangle {   // progress: 6 stages until the desktop is ready
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: logo.bottom; anchors.topMargin: logo.height * 0.5
            width: logo.width * 1.6; height: 3; radius: 1.5
            color: "#661F6FA8"
            Rectangle {
                height: parent.height; radius: parent.radius; color: "#1F6FA8"
                width: parent.width * Math.min(1, root.stage / 6)
                Behavior on width { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
            }
        }
    }
    OpacityAnimator {
        id: intro; target: content; from: 0; to: 1; duration: 400; easing.type: Easing.OutCubic
    }
    onStageChanged: if (stage == 1) intro.start()
    Component.onCompleted: intro.start()
}
