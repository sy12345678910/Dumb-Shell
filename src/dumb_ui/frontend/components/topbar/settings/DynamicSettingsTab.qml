pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import themes
import ui_components
import "controls"

ColumnLayout {
    id: root

    property string category: ""
    property string headerTitle: ""

    spacing: 14

    // function applySideEffects(key, val) {
    //     if (key === "is_dark") {
    //         Theme.isDark = val
    //         Theme.applyAccentPreset(settingsFacade.accentPresets[settingsFacade.accentPreset])
    //     } else if (key === "accent_preset") {
    //         Theme.applyAccentPreset(settingsFacade.accentPresets[val])
    //     } else if (key === "font_scale") {
    //         Theme.fontScale = val
    //     } else if (key === "font_family") {
    //         Theme.fontFamily = val
    //     } else if (key === "language") {
    //         localization.setLocale(val)
    //     }
    // }

    DumbText {
        text: root.headerTitle
        isHeader: true
        font.pixelSize: Theme.scaledFont(16)
    }

    Repeater {
        model: settingsFacade.getSchemaFields(root.category)
        delegate: SettingRow {
            id: settingDelegate
            required property var modelData

            Layout.fillWidth: true
            title: qsTranslate("SettingsSchema", modelData.title || modelData.key)
            subtitle: modelData.description ? qsTranslate("SettingsSchema", modelData.description) : ""

            SchemaSettingControl {
                fieldData: settingDelegate.modelData
                onValueCommitted: function(key, val) {
                    root.applySideEffects(key, val)
                }
            }
        }
    }

    Item { Layout.fillHeight: true }
}
