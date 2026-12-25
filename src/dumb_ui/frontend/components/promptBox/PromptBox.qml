pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import ui_components

Rectangle {
    id: root

    property alias text: promptInput.text
    property string placeholderText: qsTr("Введіть повідомлення або команду...")
    property alias firstOptions: comboOne.model
    // property alias secondOptions: comboTwo.model
    readonly property string firstValue: comboOne.currentText
    // readonly property string secondValue: comboTwo.currentText
    property bool isRunning: false

    signal submitted(string message, string option1)
    signal stopped()

    function submit() {
        if (root.isRunning)
            return false

        const trimmed = promptInput.text.trim()
        if (trimmed.length === 0)
            return false

        root.submitted(trimmed, comboOne.currentText)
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

    function syncModels() {
        modelsList.clear()
        const models = coreFacade.availableModels
        for (let i = 0; i < models.length; ++i)
            modelsList.append({ "modelName": models[i] })
    }

    Component.onCompleted: {
        coreFacade.refreshModels()
        root.syncModels()
    }

    Connections {
        target: coreFacade

        function onModelsChanged() {
            root.syncModels()
        }
    }

    ListModel {
        id: modelsList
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

            DumbComboBox {
                id: comboOne
                model: modelsList
                textRole: "modelName"
            }

            Item {
                Layout.fillWidth: true
            }
        }
    }
}
