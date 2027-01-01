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
            }
        }
    }

    Item { Layout.fillHeight: true }
}
