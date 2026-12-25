import QtQuick
import QtQuick.Layouts
import themes
import ui_components
import ".."

ColumnLayout {
    spacing: 14

    DumbText {
        text: qsTr("Система")
        isHeader: true
        font.pixelSize: Theme.scaledFont(16)
    }

    SettingRow {
        title: qsTr("Скинути налаштування")
        subtitle: qsTr("Повернути всі налаштування до значень за замовчуванням")
        DumbButton {
            text: qsTr("Скинути")
            isPrimary: true
            onClicked: {
                settingsFacade.resetToDefaults()
                settingsFacade.autoSave()
            }
        }
    }

    Item { Layout.fillHeight: true }
}
