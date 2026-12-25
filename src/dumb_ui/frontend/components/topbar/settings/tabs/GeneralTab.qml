import QtQuick
import QtQuick.Layouts
import ui_components
import ".."

SettingPage {
    title: qsTr("Загальні налаштування")

    SettingRow {
        title: qsTr("Автозапуск Dumb Shell")
        subtitle: qsTr("Запускати панель автоматично при старті сесії")
        DumbSwitcher { checked: true }
    }

    SettingRow {
        title: qsTr("Показувати спливаючі сповіщення")
        subtitle: qsTr("Системні повідомлення у верхньому куті")
        DumbSwitcher { checked: true }
    }

    SettingRow {
        title: qsTr("Мова інтерфейсу")
        DumbComboBox {
            id: langCombo
            readonly property var langCodes: ["uk", "en", "de", "es"]
            model: [
                { label: "Українська", code: "uk" },
                { label: "English", code: "en" },
                { label: "Deutsch", code: "de" },
                { label: "Español", code: "es" }
            ]
            textRole: "label"
            Component.onCompleted: {
                const idx = langCodes.indexOf(localization.locale.split("_")[0])
                currentIndex = idx >= 0 ? idx : 0
            }
            onActivated: function(index) {
                localization.setLocale(langCombo.model[index].code)
            }
        }
    }

    SettingRow {
        title: qsTr("Домашня директорія")
        DumbTextField { text: "/home/sashayuvko2"; Layout.preferredWidth: 190 }
    }

    Item { Layout.fillHeight: true }

    RowLayout {
        Layout.fillWidth: true
        Item { Layout.fillWidth: true }
        DumbButton { text: qsTr("Скасувати") }
        DumbButton { text: qsTr("Зберегти"); isPrimary: true }
    }
}
