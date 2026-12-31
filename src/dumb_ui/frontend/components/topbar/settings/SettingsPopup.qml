pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components
import topbar
import "tabs"

ShellPopup {
    id: popup
    width: 640
    height: 500
    padding: 1

    readonly property color frameBorderColor: Theme.border

    readonly property var categories: [
        { id: "interface", name: qsTr("Interface") },
        { id: "ai", name: qsTr("AI") },
        { id: "system", name: qsTr("System") },
        { id: "topbar", name: qsTr("TopBar") },
        { id: "undo", name: qsTr("Undo") }
    ]

    background: Rectangle {
        color: Theme.surface
        radius: 12
        border.color: popup.frameBorderColor
        border.width: 1
    }

    contentItem: RowLayout {
        spacing: 0

        Column {
            Layout.fillHeight: true
            Layout.preferredWidth: 140
            spacing: 4
            padding: 8

            Repeater {
                model: popup.categories
                delegate: Button {
                    id: categoryButton
                    required property var modelData
                    required property int index
                    width: parent.width
                    height: 40
                    text: modelData.name
                    background: Rectangle {
                        color: sidebar.currentIndex === categoryButton.index ? Theme.surfaceHover : "transparent"
                        radius: 6
                    }
                    contentItem: DumbText {
                        text: categoryButton.text
                        color: Theme.textPrimary
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: sidebar.currentIndex = categoryButton.index
                }
            }
        }

        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 1
            color: Theme.border
        }

        StackLayout {
            id: contentStack
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 18
            currentIndex: sidebar.currentIndex

            InterfaceTab {}
            AITab {}
            SystemTab {}
            TopBarTab {}
            UndoTab {}
        }
    }

    QtObject {
        id: sidebar
        property int currentIndex: 0
    }

    function openTab(tabId, anchor) {
        for (let i = 0; i < popup.categories.length; ++i) {
            if (popup.categories[i].id === tabId) {
                sidebar.currentIndex = i
                break
            }
        }
        if (anchor)
            popup.openBelow(anchor)
        else
            popup.open()
    }
}
