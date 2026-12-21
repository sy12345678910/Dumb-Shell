pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../themes"
import "."
import "../ui_components"

ShellPopup {
    id: root
    width: 210
    property string pendingAction: ""

    onOpened: pendingAction = ""
    onClosed: pendingAction = ""

    function requestPowerAction(actionId) {
        sysFacade.powerAction(actionId)
    }

    contentItem: ColumnLayout {
        spacing: 6

        DumbLabel {
            text: "Живлення"
            color: Theme.textSecondary
            font.pixelSize: 11
            font.bold: true
            leftPadding: 6
        }

        Repeater {
            model: [
                { id: "suspend", label: "Сплячий режим", danger: false },
                { id: "logout", label: "Вийти із системи", danger: false },
                { id: "reboot", label: "Перезавантажити", danger: true },
                { id: "shutdown", label: "Вимкнути ПК", danger: true }
            ]

            delegate: Button {
                id: actionButton
                required property var modelData
                readonly property bool isConfirming: root.pendingAction === actionButton.modelData.id

                Layout.fillWidth: true
                implicitHeight: 34

                onClicked: {
                    if (actionButton.isConfirming) {
                        root.close()
                        root.requestPowerAction(actionButton.modelData.id)
                    } else {
                        root.pendingAction = actionButton.modelData.id
                    }
                }

                contentItem: Text {
                    text: actionButton.isConfirming
                        ? ("Підтвердити: " + actionButton.modelData.label + "?")
                        : actionButton.modelData.label
                    color: actionButton.isConfirming
                        ? "#FFFFFF"
                        : (actionButton.modelData.danger ? "#F85149" : Theme.textPrimary)
                    font.pixelSize: 12
                    font.bold: actionButton.isConfirming
                    verticalAlignment: Text.AlignVCenter
                    leftPadding: 8
                }

                background: Rectangle {
                    radius: 8
                    color: actionButton.isConfirming
                        ? "#DA3633"
                        : (actionButton.hovered ? Theme.surfaceHover : "transparent")
                    Behavior on color { ColorAnimation { duration: 120 } }
                }
            }
        }
    }
}