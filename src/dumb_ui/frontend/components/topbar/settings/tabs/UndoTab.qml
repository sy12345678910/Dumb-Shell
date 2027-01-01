pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import themes
import ui_components

ColumnLayout {
    id: root
    spacing: 10

    Component.onCompleted: undoFacade.refresh()

    RowLayout {
        Layout.fillWidth: true
        spacing: 8

        DumbText {
            text: qsTr("Action History (Undo)")
            isHeader: true
            font.pixelSize: Theme.scaledFont(16)
            Layout.fillWidth: true
        }

        DumbButton {
            text: qsTr("Refresh")
            onClicked: undoFacade.refresh()
        }

        DumbButton {
            text: qsTr("Clear")
            onClicked: undoFacade.clearHistory()
        }
    }

    ListView {
        id: listView
        Layout.fillWidth: true
        Layout.fillHeight: true
        clip: true
        spacing: 6
        model: undoFacade.entries

        delegate: Rectangle {
            id: rowCard
            required property var modelData
            width: listView.width
            implicitHeight: rowContent.implicitHeight + 16
            radius: 8
            color: Theme.bg
            border.color: Theme.border
            border.width: 1

            RowLayout {
                id: rowContent
                anchors.fill: parent
                anchors.margins: 8
                spacing: 8

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    DumbText {
                        text: rowCard.modelData.toolName + " · " + rowCard.modelData.createdAt
                        font.pixelSize: Theme.scaledFont(11)
                        color: Theme.textSecondary
                    }

                    DumbText {
                        text: rowCard.modelData.summary
                        font.pixelSize: Theme.scaledFont(12)
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                }

                DumbText {
                    text: rowCard.modelData.isReverted
                        ? qsTr("Reverted")
                        : rowCard.modelData.revertFailed
                            ? qsTr("Undo failed")
                            : (rowCard.modelData.reversible ? qsTr("Undoable") : qsTr("Audit"))
                    font.pixelSize: Theme.scaledFont(11)
                    color: rowCard.modelData.isReverted
                        ? Theme.textSecondary
                        : (rowCard.modelData.revertFailed ? Theme.danger : Theme.accent)
                }

                DumbButton {
                    visible: Boolean(rowCard.modelData.reversible && !rowCard.modelData.isReverted)
                    text: qsTr("Undo")
                    onClicked: undoFacade.revert(rowCard.modelData.id)
                }
            }
        }
    }
}
