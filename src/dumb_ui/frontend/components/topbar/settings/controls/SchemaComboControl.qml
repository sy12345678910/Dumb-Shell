pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import ui_components

DumbComboBox {
    id: root

    required property string fieldKey
    property var options: []
    property bool isModelPicker: false

    signal valueCommitted(var newValue)

    model: isModelPicker ? coreFacade.availableModels : options
    textRole: isModelPicker ? "" : "label"
    Layout.preferredWidth: 200

    function syncIndex() {
        const currentVal = settingsFacade.getValue(root.fieldKey)
        if (root.isModelPicker) {
            const idx = find(String(currentVal))
            currentIndex = idx >= 0 ? idx : (count > 0 ? 0 : -1)
            return
        }
        const idx = options.findIndex(item => item.value === currentVal)
        currentIndex = idx >= 0 ? idx : 0
    }

    Component.onCompleted: {
        if (root.isModelPicker && coreFacade.availableModels.length === 0)
            coreFacade.refreshModels()
        syncIndex()
    }
    onModelChanged: syncIndex()

    Connections {
        target: coreFacade
        enabled: root.isModelPicker
        function onModelsChanged() { root.syncIndex() }
    }

    Connections {
        target: settingsFacade
        function onSettingsChanged() { root.syncIndex() }
    }

    onActivated: function(index) {
        if (index < 0)
            return
        const newVal = root.isModelPicker ? textAt(index) : options[index].value
        settingsFacade.setValue(root.fieldKey, newVal)
        settingsFacade.autoSave()
        root.valueCommitted(newVal)
    }
}
