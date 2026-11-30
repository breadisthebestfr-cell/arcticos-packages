// The ArcticOS logo and wordmark, top-right. The logo is a PNG made by the
// arcticos-branding package (Qt's SVG renderer can't draw its cut lines).
import QtQuick

Row {
    id: brand
    property Ui ui
    property string logoDir: "/usr/share/arcticos/logo"
    spacing: 10 * ui.s

    Image {
        readonly property real px: 30 * brand.ui.s
        width: px
        height: px
        anchors.verticalCenter: parent.verticalCenter
        // the next PNG size up from twice what's shown (sharp on HiDPI too)
        readonly property int file: px <= 32 ? 64 : px <= 64 ? 128 : px <= 128 ? 256 : 512
        source: "file://" + brand.logoDir + "/arcticos-logo-" + file + ".png"
        sourceSize.width: file
        sourceSize.height: file
        smooth: true
        mipmap: true
        asynchronous: true
    }
    Text {
        anchors.verticalCenter: parent.verticalCenter
        text: "ArcticOS"
        font.family: brand.ui.displayFont
        font.weight: Font.Normal
        font.pixelSize: 20 * brand.ui.s
        font.letterSpacing: 0.5 * brand.ui.s
        color: brand.ui.slate
    }
}
