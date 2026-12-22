import QtQuick
import QtQuick.Layouts
import "../../../../themes"
import "../../../ui_components"
import ".."

SettingPage {
    title: "Вигляд та Тема"

    SettingRow {
        title: "Темний режим"
        subtitle: "Перемикання між світлою та темною палітрою"
        DumbSwitcher {
            checked: Theme.isDark
            onToggled: Theme.isDark = checked
        }
    }

    SettingRow {
        title: "Позиція верхньої панелі"
        DumbComboBox { model: ["Зверху", "Знизу"] }
    }

    SettingRow {
        title: "Шрифт інтерфейсу"
        DumbComboBox { model: ["Inter", "JetBrains Mono", "Noto Sans", "System Default"] }
    }

    SettingRow {
        title: "Розмиття фону (Blur)"
        DumbSwitcher { checked: false }
    }

    Item { Layout.fillHeight: true }
}
