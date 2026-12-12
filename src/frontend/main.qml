import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts
import "themes"
import "components"
import "components/topbar"

Window {
    id: mainWindow
    width: 800
    height: 480
    visible: true
    color: Theme.bg
    title: "Dumb Shell"

    Component.onCompleted: {
        Theme.isDark = snapshotFacade.loadTheme()
    }

    property string outputText: ""

    Rectangle {
        anchors.fill: parent
        color: Theme.bg
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 12

        TopBar {
            id: topBar
            Layout.alignment: Qt.AlignRight
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            TextArea {
                readOnly: true
                wrapMode: TextArea.Wrap
                text: mainWindow.outputText !== "" ? mainWindow.outputText : "Тут буде текст відповіді..."
                color: mainWindow.outputText !== "" ? Theme.textPrimary : Theme.textSecondary
                font.pixelSize: 14
                padding: 8
                background: null
            }
        }

        PromptBox {
            Layout.fillWidth: true
            onSubmitted: function(message, option1, option2) {
                mainWindow.outputText = "[" + option1 + " | " + option2 + "]\n" + message
            }
        }
    }
}
