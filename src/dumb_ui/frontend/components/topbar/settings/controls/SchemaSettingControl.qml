pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import ui_components

Loader {
    id: root

    required property var fieldData
    readonly property string fieldKey: fieldData.key
    readonly property string controlType: fieldData.control || "text"

    signal valueCommitted(string key, var newValue)

    Layout.preferredWidth: controlType === "slider" ? 240 : (item ? item.implicitWidth : -1) // qmllint disable missing-property

    active: true
    sourceComponent: {
        if (controlType === "switch") return switchComp
        if (controlType === "accent_picker") return accentComp
        if (controlType === "slider") return sliderComp
        if (controlType === "spinbox") return spinboxComp
        if (controlType === "combo") return comboComp
        if (controlType === "model_combo") return modelComboComp
        if (controlType === "password") return passwordComp
        return textComp
    }

    Component {
        id: switchComp
        DumbSwitcher {
            id: switcher
            checked: Boolean(settingsFacade.getValue(root.fieldKey))
            onToggled: {
                settingsFacade.setValue(root.fieldKey, switcher.checked)
                settingsFacade.autoSave()
                root.valueCommitted(root.fieldKey, switcher.checked)
            }
            Connections {
                target: settingsFacade
                function onSettingsChanged() { switcher.checked = Boolean(settingsFacade.getValue(root.fieldKey)) }
            }
        }
    }

    Component {
        id: accentComp
        AccentPickerControl {
            fieldKey: root.fieldKey
            onValueCommitted: function(val) { root.valueCommitted(root.fieldKey, val) }
        }
    }

    Component {
        id: sliderComp
        DumbSlider {
            id: slider
            from: root.fieldData.minimum !== undefined ? root.fieldData.minimum : 0.0
            to: root.fieldData.maximum !== undefined ? root.fieldData.maximum : 1.0
            stepSize: root.fieldData.step !== undefined ? root.fieldData.step : 0.1
            value: Number(settingsFacade.getValue(root.fieldKey))
            label: ""
            showValue: true
            Layout.preferredWidth: 220
            onMoved: {
                settingsFacade.setValue(root.fieldKey, value)
                saveDebounce.restart()
                root.valueCommitted(root.fieldKey, value)
            }
            Timer {
                id: saveDebounce
                interval: 350
                onTriggered: settingsFacade.autoSave()
            }
            Connections {
                target: settingsFacade
                function onSettingsChanged() { slider.value = Number(settingsFacade.getValue(root.fieldKey)) }
            }
        }
    }

    Component {
        id: spinboxComp
        DumbSpinBox {
            id: spinbox
            from: root.fieldData.minimum !== undefined ? root.fieldData.minimum : 0
            to: root.fieldData.maximum !== undefined ? root.fieldData.maximum : 100
            value: Number(settingsFacade.getValue(root.fieldKey))
            Layout.preferredWidth: 120
            onValueModified: {
                settingsFacade.setValue(root.fieldKey, value)
                settingsFacade.autoSave()
                root.valueCommitted(root.fieldKey, value)
            }
            Connections {
                target: settingsFacade
                function onSettingsChanged() { spinbox.value = Number(settingsFacade.getValue(root.fieldKey)) }
            }
        }
    }

    Component {
        id: comboComp
        SchemaComboControl {
            fieldKey: root.fieldKey
            options: root.fieldData.options || []
            onValueCommitted: function(val) { root.valueCommitted(root.fieldKey, val) }
        }
    }

    Component {
        id: modelComboComp
        SchemaComboControl {
            fieldKey: root.fieldKey
            isModelPicker: true
            onValueCommitted: function(val) { root.valueCommitted(root.fieldKey, val) }
        }
    }

    Component {
        id: passwordComp
        DumbTextField {
            id: secretField
            text: String(settingsFacade.getValue(root.fieldKey) || "")
            echoMode: TextInput.Password
            placeholderText: qsTr("Enter API key...")
            Layout.preferredWidth: 220
            onEditingFinished: {
                settingsFacade.setValue(root.fieldKey, text)
                settingsFacade.autoSave()
                root.valueCommitted(root.fieldKey, text)
            }
            Connections {
                target: settingsFacade
                function onSettingsChanged() {
                    if (!secretField.activeFocus)
                        secretField.text = String(settingsFacade.getValue(root.fieldKey) || "")
                }
            }
        }
    }

    Component {
        id: textComp
        DumbTextField {
            id: textField
            text: String(settingsFacade.getValue(root.fieldKey) || "")
            Layout.preferredWidth: 160
            onEditingFinished: {
                settingsFacade.setValue(root.fieldKey, text)
                settingsFacade.autoSave()
                root.valueCommitted(root.fieldKey, text)
            }
            Connections {
                target: settingsFacade
                function onSettingsChanged() {
                    textField.text = String(settingsFacade.getValue(root.fieldKey) || "")
                }
            }
        }
    }
}
