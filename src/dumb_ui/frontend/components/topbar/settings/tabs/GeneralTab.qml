import QtQuick
import QtQuick.Layouts
import "../../../ui_components"
import ".."

SettingPage {
    title: "Загальні налаштування"

    SettingRow {
        title: "Автозапуск Dumb Shell"
        subtitle: "Запускати панель автоматично при старті сесії"
        DumbSwitcher { checked: true }
    }

    SettingRow {
        title: "Показувати спливаючі сповіщення"
        subtitle: "Системні повідомлення у верхньому куті"
        DumbSwitcher { checked: true }
    }

    SettingRow {
        title: "Мова інтерфейсу"
        DumbComboBox { model: ["Українська", "English"] }
    }

    SettingRow {
        title: "Домашня директорія"
        DumbTextField { text: "/home/sashayuvko2"; Layout.preferredWidth: 190 }
    }

    Item { Layout.fillHeight: true }

    RowLayout {
        Layout.fillWidth: true
        Item { Layout.fillWidth: true }
        DumbButton { text: "Скасувати" }
        DumbButton { text: "Зберегти"; isPrimary: true }
    }
}
