pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../themes"
import "."
import "../ui_components"

Rectangle {
    id: root

    property alias text: promptInput.text
    property string placeholderText: "Введіть повідомлення або команду..."
    property alias firstOptions: comboOne.model
    property alias secondOptions: comboTwo.model
    readonly property string firstValue: comboOne.currentText
    readonly property string secondValue: comboTwo.currentText
    property bool isRunning: false

    signal submitted(string message, string option1, string option2)
    signal stopped()

    function submit() {
        if (root.isRunning)
            return false

        const trimmed = promptInput.text.trim()
        if (trimmed.length === 0)
            return false

        root.submitted(trimmed, comboOne.currentText, comboTwo.currentText)
        promptInput.clear()
        return true
    }

    function stop() {
        if (!root.isRunning)
            return false

        root.stopped()
        promptInput.focusInput()
        return true
    }

    implicitHeight: contentCol.implicitHeight + 20
    radius: 12
    color: Theme.surface
    border.width: 1
    border.color: promptInput.text.length > 0 || promptInput.inputFocused
        ? Theme.accent
        : Theme.border

    ColumnLayout {
        id: contentCol
        anchors.fill: parent
        anchors.margins: 10
        spacing: 8

        PromptInput {
            id: promptInput
            Layout.fillWidth: true
            placeholderText: root.placeholderText
            isRunning: root.isRunning

            onSubmitRequested: root.submit()
            onStopRequested: root.stop()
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

            // StyledComboBox {
            //     id: comboOne
            //     model: ["Модель 1", "Модель 2", "Модель 3"]
            // }

            // StyledComboBox {
            //     id: comboTwo
            //     model: ["Режим: Чат", "Режим: Shell", "Режим: Пошук"]
            // }
            DumbComboBox {
                id: comboOne
                model: ["Модель 1", "Модель 2", "Модель 3"]
            }

            DumbComboBox {
                id: comboTwo
                model: ["Режим: Чат", "Режим: Shell", "Режим: Пошук"]
            }

            Item {
                Layout.fillWidth: true
            }
        }
    }
}
