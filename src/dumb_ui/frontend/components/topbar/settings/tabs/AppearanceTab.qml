import QtQuick
import QtQuick.Layouts
import themes
import ui_components
import ".."

SettingPage {
    title: qsTr("Вигляд та Тема")

    SettingRow {
        title: qsTr("Темний режим")
        subtitle: qsTr("Перемикання між світлою та темною палітрою")
        DumbSwitcher {
            checked: Theme.isDark
            onToggled: Theme.isDark = checked
        }
    }

    SettingRow {
        title: qsTr("Позиція верхньої панелі")
        DumbComboBox { model: [qsTr("Зверху"), qsTr("Знизу")] }
    }

    SettingRow {
        title: qsTr("Шрифт інтерфейсу")
        DumbComboBox { model: ["Inter", "JetBrains Mono", "Noto Sans", "System Default"] }
    }

    SettingRow {
        title: qsTr("Розмиття фону (Blur)")
        DumbSwitcher { checked: false }
    }

    Item { Layout.fillHeight: true }
}
