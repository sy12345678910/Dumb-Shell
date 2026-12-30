pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import themes

RowLayout {
    id: root

    required property string fieldKey
    property string selectedPreset: String(settingsFacade.getValue(root.fieldKey))
    signal valueCommitted(var newValue)

    spacing: 6

    Connections {
        target: settingsFacade
        function onSettingsChanged() {
            root.selectedPreset = String(settingsFacade.getValue(root.fieldKey))
        }
    }

    Repeater {
        model: Object.keys(settingsFacade.accentPresets)
        delegate: Item {
            id: presetDelegate
            required property string modelData
            implicitWidth: 32
            implicitHeight: 32
            Layout.preferredWidth: 32
            Layout.preferredHeight: 32

            Rectangle {
                anchors.fill: parent
                anchors.margins: 2
                radius: 6
                color: settingsFacade.accentPresets[presetDelegate.modelData][Theme.isDark ? 1 : 0]
                border.color: root.selectedPreset === presetDelegate.modelData
                    ? Theme.textPrimary
                    : Theme.border
                border.width: root.selectedPreset === presetDelegate.modelData ? 3 : 1

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        root.selectedPreset = presetDelegate.modelData
                        settingsFacade.setValue(root.fieldKey, presetDelegate.modelData)
                        settingsFacade.autoSave()
                        root.valueCommitted(presetDelegate.modelData)
                    }
                }
            }
        }
    }
}
