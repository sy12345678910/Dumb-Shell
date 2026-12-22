import QtQuick
import QtQuick.Layouts
import "../../../themes"
import "../../ui_components"

Rectangle {
    id: sidebar
    property int currentTab: 0
    property var categories: []
    signal restartRequested()

    readonly property color sidebarColor: Theme.isDark ? "#090D12" : "#E8ECF1"
    readonly property color borderColor: Theme.isDark ? "#444C56" : "#B8C0CC"

    Layout.preferredWidth: 185
    Layout.fillHeight: true
    color: sidebarColor
    topLeftRadius: 11
    bottomLeftRadius: 11

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 4

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 6
            Layout.topMargin: 2
            Layout.bottomMargin: 8

            DumbText { text: "Налаштування"; isHeader: true; Layout.fillWidth: true }
            DumbLabel { text: "v0.1"; isBadge: true; isMuted: true }
        }

        Repeater {
            model: sidebar.categories

            delegate: Rectangle {
                id: navItem
                Layout.fillWidth: true
                height: 36
                radius: 8

                readonly property bool isSelected: sidebar.currentTab === index
                color: isSelected
                       ? (Theme.isDark ? Theme.surfaceHover : Theme.surface)
                       : (mouseArea.containsMouse ? Qt.rgba(Theme.textPrimary.r, Theme.textPrimary.g, Theme.textPrimary.b, 0.06) : "transparent")

                Behavior on color { ColorAnimation { duration: 100 } }

                Rectangle {
                    visible: navItem.isSelected
                    width: 3; height: 16; radius: 2
                    color: Theme.accent
                    anchors.left: parent.left
                    anchors.leftMargin: 4
                    anchors.verticalCenter: parent.verticalCenter
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 8
                    spacing: 10

                    DumbIcon {
                        source: modelData.icon
                        size: 16
                        color: navItem.isSelected ? Theme.textPrimary : Theme.textSecondary
                    }

                    DumbText {
                        text: modelData.name
                        Layout.fillWidth: true
                        font.bold: navItem.isSelected
                        color: navItem.isSelected ? Theme.textPrimary : Theme.textSecondary
                    }
                }

                MouseArea {
                    id: mouseArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sidebar.currentTab = index
                }
            }
        }

        Item { Layout.fillHeight: true }

        DumbButton {
            Layout.fillWidth: true
            text: "Перезапустити UI"
            onClicked: sidebar.restartRequested()
        }
    }

    Rectangle {
        width: 1
        height: parent.height
        anchors.right: parent.right
        color: sidebar.borderColor
    }
}
