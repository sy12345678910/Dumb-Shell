import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../themes"
import "../ui_components"

Popup {
    id: popup
    width: 620
    height: 440
    padding: 1
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

    property int currentTab: 0

    readonly property color sidebarColor: Theme.isDark ? "#090D12" : "#E8ECF1"
    readonly property color frameBorderColor: Theme.isDark ? "#444C56" : "#B8C0CC"

    readonly property var categories: [
        { name: "Загальні", icon: Theme.icon("settings") },
        { name: "Вигляд та Тема", icon: Theme.icon("dark_mode") },
        { name: "Звук і Екран", icon: Theme.icon("brightness") },
        { name: "Мережа", icon: Theme.icon("wifi") },
        { name: "Система і Логи", icon: Theme.icon("terminal") },
        { name: "Про оболонку", icon: Theme.icon("power") }
    ]

    // Фон + рамка поверх нього (тепер Layout на них не свариться)
    background: Rectangle {
        color: Theme.surface
        radius: 12

        Rectangle {
            anchors.fill: parent
            z: 10
            color: "transparent"
            border.color: popup.frameBorderColor
            border.width: 1
            radius: 12
        }
    }

    contentItem: RowLayout {
        spacing: 0

        // 1. ЛІВА ПАНЕЛЬ (Sidebar)
        Rectangle {
            Layout.preferredWidth: 185
            Layout.fillHeight: true
            color: popup.sidebarColor
            topLeftRadius: 11
            bottomLeftRadius: 11

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 4

                RowLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 6
                    Layout.topMargin: 2
                    Layout.bottomMargin: 8

                    DumbText {
                        text: "Налаштування"
                        isHeader: true
                        Layout.fillWidth: true
                    }

                    DumbLabel {
                        text: "v0.1"
                        isBadge: true
                        isMuted: true
                    }
                }

                Repeater {
                    model: popup.categories

                    delegate: Rectangle {
                        id: navItem
                        Layout.fillWidth: true
                        height: 36
                        radius: 8

                        readonly property bool isSelected: popup.currentTab === index
                        color: isSelected
                               ? (Theme.isDark ? Theme.surfaceHover : Theme.surface)
                               : (mouseArea.containsMouse ? Qt.rgba(Theme.textPrimary.r, Theme.textPrimary.g, Theme.textPrimary.b, 0.06) : "transparent")

                        Behavior on color { ColorAnimation { duration: 100 } }

                        Rectangle {
                            visible: navItem.isSelected
                            width: 3
                            height: 16
                            radius: 2
                            color: Theme.accent
                            anchors.left: parent.left
                            anchors.leftMargin: 4
                            anchors.verticalCenter: parent.verticalCenter
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 8
                            spacing: 10

                            Image {
                                source: modelData.icon
                                sourceSize: Qt.size(16, 16)
                                opacity: navItem.isSelected ? 1.0 : 0.65
                            }

                            DumbText {
                                text: modelData.name
                                Layout.fillWidth: true
                                font.bold: navItem.isSelected
                                color: navItem.isSelected ? Theme.textPrimary : Theme.textSecondary
                            }
                        }

                        MouseArea {
                            id: mouseArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: popup.currentTab = index
                        }
                    }
                }

                Item { Layout.fillHeight: true }

                DumbButton {
                    Layout.fillWidth: true
                    text: "Перезапустити UI"
                }
            }

            Rectangle {
                width: 1
                height: parent.height
                anchors.right: parent.right
                color: popup.frameBorderColor
            }
        }

        // 2. ПРАВА ЧАСТИНА (Вміст категорій із прокруткою)
        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 18
            currentIndex: popup.currentTab

            // --- ВКЛАДКА 0: ЗАГАЛЬНІ ---
            ColumnLayout {
                spacing: 14
                DumbText { text: "Загальні налаштування"; isHeader: true; font.pixelSize: 16 }

                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        spacing: 2; Layout.fillWidth: true
                        DumbText { text: "Автозапуск Dumb Shell" }
                        DumbText { text: "Запускати панель автоматично при старті сесії"; isMuted: true; font.pixelSize: 11 }
                    }
                    DumbSwitcher { checked: true }
                }

                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        spacing: 2; Layout.fillWidth: true
                        DumbText { text: "Показувати спливаючі сповіщення" }
                        DumbText { text: "Системні повідомлення у верхньому куті"; isMuted: true; font.pixelSize: 11 }
                    }
                    DumbSwitcher { checked: true }
                }

                RowLayout {
                    Layout.fillWidth: true
                    DumbText { text: "Мова інтерфейсу"; Layout.fillWidth: true }
                    DumbComboBox { model: ["Українська", "English", "Polski"] }
                }

                RowLayout {
                    Layout.fillWidth: true
                    DumbText { text: "Домашня директорія"; Layout.fillWidth: true }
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

            // --- ВКЛАДКА 1: ВИГЛЯД ТА ТЕМА ---
            ColumnLayout {
                spacing: 14
                DumbText { text: "Вигляд та Тема"; isHeader: true; font.pixelSize: 16 }

                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        spacing: 2; Layout.fillWidth: true
                        DumbText { text: "Темний режим" }
                        DumbText { text: "Перемикання між світлою та темною палітрою"; isMuted: true; font.pixelSize: 11 }
                    }
                    DumbSwitcher {
                        checked: Theme.isDark
                        onToggled: Theme.isDark = checked
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    DumbText { text: "Позиція верхньої панелі"; Layout.fillWidth: true }
                    DumbComboBox { model: ["Зверху", "Знизу"] }
                }

                RowLayout {
                    Layout.fillWidth: true
                    DumbText { text: "Шрифт інтерфейсу"; Layout.fillWidth: true }
                    DumbComboBox { model: ["Inter", "JetBrains Mono", "Noto Sans", "System Default"] }
                }

                RowLayout {
                    Layout.fillWidth: true
                    DumbText { text: "Розмиття фону (Blur)"; Layout.fillWidth: true }
                    DumbSwitcher { checked: false }
                }

                Item { Layout.fillHeight: true }
            }

            // --- ВКЛАДКА 2: ЗВУК І ЕКРАН ---
            ColumnLayout {
                spacing: 14
                DumbText { text: "Звук і Екран"; isHeader: true; font.pixelSize: 16 }

                RowLayout {
                    Layout.fillWidth: true
                    DumbText { text: "Пристрій виводу"; Layout.fillWidth: true }
                    DumbComboBox { Layout.preferredWidth: 200; model: ["Вбудовані динаміки", "Навушники (USB)", "HDMI Audio"] }
                }

                RowLayout {
                    Layout.fillWidth: true
                    DumbText { text: "Дозволити гучність > 100%"; Layout.fillWidth: true }
                    DumbSwitcher { checked: false }
                }

                RowLayout {
                    Layout.fillWidth: true
                    DumbText { text: "Автояскравість вночі"; Layout.fillWidth: true }
                    DumbSwitcher { checked: true }
                }

                RowLayout {
                    Layout.fillWidth: true
                    DumbText { text: "Тайм-аут екрана"; Layout.fillWidth: true }
                    DumbComboBox { model: ["5 хвилин", "15 хвилин", "30 хвилин", "Ніколи"] }
                }

                Item { Layout.fillHeight: true }
            }

// --- ВКЛАДКА 3: МЕРЕЖА ---
ColumnLayout {
spacing: 14
DumbText { text: "Мережа та З'єднання"; isHeader: true; font.pixelSize: 16 }
RowLayout {
Layout.fillWidth: true
DumbText { text: "Статус Wi-Fi"; Layout.fillWidth: true }
DumbLabel { text: "Підключено"; isBadge: true; isAccent: true }
}
RowLayout {
Layout.fillWidth: true
DumbText { text: "Локальна IP-адреса"; Layout.fillWidth: true }
DumbLabel { text: "192.168.1.42"; isBadge: true; isMuted: true }
}
RowLayout {
Layout.fillWidth: true
DumbText { text: "DNS сервер"; Layout.fillWidth: true }
DumbTextField { text: "1.1.1.1"; Layout.preferredWidth: 150 }
}
RowLayout {
Layout.fillWidth: true
DumbText { text: "Автопідключення до VPN"; Layout.fillWidth: true }
DumbSwitcher { checked: false }
}
Item { Layout.fillHeight: true }
}
// --- ВКЛАДКА 4: СИСТЕМА І ЛОГИ ---
ColumnLayout {
spacing: 12
DumbText { text: "Система і Логи"; isHeader: true; font.pixelSize: 16 }
RowLayout {
Layout.fillWidth: true
DumbText { text: "Команда термінала"; Layout.fillWidth: true }
DumbTextField { text: "kitty"; Layout.preferredWidth: 160 }
}
DumbText { text: "Останні події оболонки:"; isMuted: true }
DumbTextArea {
Layout.fillWidth: true
Layout.fillHeight: true
readOnly: true
text: "[12:01:14] Dumb Shell ініціалізовано\n[12:01:15] Тема завантажена: " + (Theme.isDark ? "Dark" : "Light") + "\n[12:02:40] SysFacade: підключено\n[12:04:12] Очікування подій..."
}
RowLayout {
Layout.fillWidth: true
DumbButton { text: "Очистити логи" }
Item { Layout.fillWidth: true }
DumbButton { text: "Скинути конфіг" }
}
}
// --- ВКЛАДКА 5: ПРО ОБОЛОНКУ ---
ColumnLayout {
spacing: 12
DumbText { text: "Dumb Shell UI"; isHeader: true; font.pixelSize: 18 }
DumbText { text: "Мінімалістична десктопна панель на базі Qt6 / QML та Python."; isMuted: true; wrapMode: Text.WordWrap; Layout.fillWidth: true }
Rectangle {
Layout.fillWidth: true
height: 1
color: Theme.border
}
RowLayout {
Layout.fillWidth: true
DumbText { text: "Версія збірки"; Layout.fillWidth: true }
DumbLabel { text: "0.1.0-alpha"; isBadge: true }
}
RowLayout {
Layout.fillWidth: true
DumbText { text: "Фреймворк"; Layout.fillWidth: true }
DumbLabel { text: "PySide6 / QtQuick"; isBadge: true; isMuted: true }
}
Item { Layout.fillHeight: true }
}
}
}
}