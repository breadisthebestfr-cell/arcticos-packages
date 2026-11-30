/* ArcticOS installer: what is shown while the system is being copied.
 * Three plain slides in the ArcticOS palette (Snow background, Slate
 * text, Ice Blue headings). */
import QtQuick 2.0
import calamares.slideshow 1.0

Presentation {
    id: presentation

    function nextSlide() { presentation.goToNextSlide(); }

    Timer {
        id: advanceTimer
        interval: 8000
        running: presentation.activatedInCalamares
        repeat: true
        onTriggered: nextSlide()
    }

    Rectangle { anchors.fill: parent; color: "#FFFFFF"; z: -1 }

    Slide {
        Image {
            id: logo1
            source: "logo.svg"
            width: 140; height: 140
            sourceSize.width: 280; sourceSize.height: 280
            fillMode: Image.PreserveAspectFit
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -60
        }
        Text {
            anchors.top: logo1.bottom; anchors.topMargin: 24
            anchors.horizontalCenter: parent.horizontalCenter
            text: "Installing ArcticOS"
            color: "#1F6FA8"; font.pixelSize: 26; font.weight: Font.DemiBold
        }
        Text {
            anchors.top: logo1.bottom; anchors.topMargin: 68
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width * 0.7
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
            text: "This takes a few minutes. The PC can stay as it is: nothing needs your attention."
            color: "#1C2B3A"; font.pixelSize: 15
        }
    }
    Slide {
        Text {
            anchors.centerIn: parent; anchors.verticalCenterOffset: -30
            text: "Undo any update"
            color: "#1F6FA8"; font.pixelSize: 26; font.weight: Font.DemiBold
        }
        Text {
            anchors.centerIn: parent; anchors.verticalCenterOffset: 20
            width: parent.width * 0.7
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
            text: "frost takes a snapshot before every change. If something breaks, 'frost rollback' brings the system back, and your files in /home stay as they are."
            color: "#1C2B3A"; font.pixelSize: 15
        }
    }
    Slide {
        Text {
            anchors.centerIn: parent; anchors.verticalCenterOffset: -30
            text: "Apps and games"
            color: "#1F6FA8"; font.pixelSize: 26; font.weight: Font.DemiBold
        }
        Text {
            anchors.centerIn: parent; anchors.verticalCenterOffset: 20
            width: parent.width * 0.7
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
            text: "Firefox, Dolphin, Konsole and the KDE apps are ready. More apps come from Discover (Flathub)."
            color: "#1C2B3A"; font.pixelSize: 15
        }
    }

    function onActivate() { presentation.currentSlide = 0; }
    function onLeave() { }
}
