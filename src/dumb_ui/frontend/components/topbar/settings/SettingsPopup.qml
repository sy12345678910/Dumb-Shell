import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components
import "tabs"

Popup {
    id: popup
    width: 640
    height: 500
    padding: 1
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

    readonly property color frameBorderColor: Theme.isDark ? "#444C56" : "#B8C0CC"

    readonly property var categories: [
        { id: "interface", name: qsTr("Інтерфейс"), icon: Theme.icon("settings") },
        { id: "ai", name: qsTr("ШІ"), icon: Theme.icon("smart_toy") },
        { id: "system", name: qsTr("Система"), icon: Theme.icon("terminal") }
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
                    width: parent.width
                    height: 40
                    text: modelData.name
                    background: Rectangle {
                        color: sidebar.currentIndex === index ? Theme.surfaceHover : "transparent"
                        radius: 6
                    }
                    contentItem: DumbText {
                        text: parent.text
                        color: Theme.textPrimary
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: sidebar.currentIndex = index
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
        }
    }

    property int currentIndex: 0
    Binding on currentIndex { value: sidebar.currentIndex }

    QtObject {
        id: sidebar
        property int currentIndex: 0
    }
}
