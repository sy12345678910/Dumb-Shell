import QtQuick
import QtQuick.Controls
import QtQuick.Controls.impl
import QtQuick.Layouts
import "../themes"

Rectangle {
    id: root

    property alias text: inputField.text
    property string placeholderText: "Введіть повідомлення або команду..."
    property alias firstOptions: comboOne.model
    property alias secondOptions: comboTwo.model
    readonly property string firstValue: comboOne.currentText
    readonly property string secondValue: comboTwo.currentText

    signal submitted(string message, string option1, string option2)

    function submit() {
        const trimmed = inputField.text.trim()
        if (trimmed.length === 0)
            return
        root.submitted(trimmed, comboOne.currentText, comboTwo.currentText)
        inputField.clear()
    }

    implicitHeight: contentCol.implicitHeight + 20
    radius: 12
    color: Theme.surface
    border.width: 1
    border.color: inputField.activeFocus ? Theme.accent : Theme.border

    component StyledComboBox: ComboBox {
        id: combo
        implicitHeight: 32
        implicitWidth: Math.max(130, contentItem.implicitWidth + 36)
        font.pixelSize: 12
        font.bold: true

        indicator: IconImage {
            x: combo.width - width - 8
            y: (combo.height - height) / 2
            source: Qt.resolvedUrl("../icons/arrow_drop_down.svg")
            sourceSize.width: 24
            sourceSize.height: 24
            width: 16
            height: 16
            color: Theme.textSecondary
        }

        contentItem: Text {
            leftPadding: 10
            rightPadding: 26
            text: combo.displayText
            font: combo.font
            color: Theme.textPrimary
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: 8
            color: combo.down ? Theme.border : (combo.hovered ? Theme.surfaceHover : Theme.bg)
            border.width: 1
            border.color: combo.activeFocus || combo.popup.visible ? Theme.accent : Theme.border
        }

        delegate: ItemDelegate {
            id: itemDelegate
            width: combo.width
            height: 32
            highlighted: combo.highlightedIndex === index

            contentItem: Text {
                text: modelData
                color: Theme.textPrimary
                font.pixelSize: 12
                font.bold: combo.currentIndex === index
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }

            background: Rectangle {
                radius: 6
                color: itemDelegate.highlighted || itemDelegate.hovered ? Theme.surfaceHover : "transparent"
            }
        }

        popup: Popup {
            y: combo.height + 4
            width: combo.width
            implicitHeight: Math.min(contentItem.implicitHeight + 8, 180)
            padding: 4

            contentItem: ListView {
                clip: true
                implicitHeight: contentHeight
                model: combo.popup.visible ? combo.delegateModel : null
                currentIndex: combo.highlightedIndex
            }

            background: Rectangle {
                radius: 8
                color: Theme.surface
                border.width: 1
                border.color: Theme.border
            }
        }
    }

    ColumnLayout {
        id: contentCol
        anchors.fill: parent
        anchors.margins: 10
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            TextField {
                id: inputField
                Layout.fillWidth: true
                implicitHeight: 36
                placeholderText: root.placeholderText
                placeholderTextColor: Theme.textSecondary
                color: Theme.textPrimary
                selectionColor: Theme.accent
                selectedTextColor: Theme.bg
                font.pixelSize: 14
                verticalAlignment: TextInput.AlignVCenter
                leftPadding: 6
                rightPadding: 6
                background: null
                onAccepted: root.submit()
            }

            ToolButton {
                id: sendBtn
                implicitWidth: 32
                implicitHeight: 32
                padding: 0
                enabled: inputField.text.trim().length > 0
                onClicked: root.submit()

                contentItem: IconImage {
                    anchors.centerIn: parent
                    source: Qt.resolvedUrl("../icons/send.svg")
                    sourceSize.width: 24
                    sourceSize.height: 24
                    width: 16
                    height: 16
                    color: sendBtn.enabled ? Theme.accent : Theme.textSecondary
                }

                background: Rectangle {
                    radius: 8
                    color: sendBtn.down ? Theme.border : (sendBtn.hovered ? Theme.surfaceHover : "transparent")
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            height: 1
            color: Theme.border
            opacity: 0.6
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            StyledComboBox {
                id: comboOne
                model: ["Модель 1", "Модель 2", "Модель 3"]
            }

            StyledComboBox {
                id: comboTwo
                model: ["Режим: Чат", "Режим: Shell", "Режим: Пошук"]
            }

            Item {
                Layout.fillWidth: true
            }
        }
    }
}
