pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes

SpinBox {
    id: control
    implicitHeight: 32
    implicitWidth: 120
    hoverEnabled: true
    editable: true

    property string label: ""

    // Вимикаємо вбудовані індикатори, щоб вони не перехоплювали кліки
    up.indicator: Item {}
    down.indicator: Item {}

    background: Rectangle {
        radius: 8
        color: control.hovered ? Theme.surfaceHover : Theme.bg
        border.color: control.activeFocus || input.activeFocus ? Theme.accent : Theme.border
        border.width: 1
    }

    contentItem: RowLayout {
        spacing: 4

        DumbText {
            text: control.label
            color: Theme.textSecondary
            font.pixelSize: Theme.scaledFont(11)
            Layout.leftMargin: 10
            visible: control.label !== ""
        }

        TextInput {
            id: input
            Layout.fillWidth: true
            Layout.leftMargin: control.label === "" ? 10 : 0
            Layout.rightMargin: 4
            text: control.textFromValue(control.value, control.locale)
            font.pixelSize: Theme.scaledFont(12)
            font.family: Theme.resolvedFontFamily
            color: Theme.textPrimary
            horizontalAlignment: Text.AlignRight
            verticalAlignment: Text.AlignVCenter
            selectByMouse: true
            validator: control.validator
            inputMethodHints: Qt.ImhFormattedNumbersOnly

            onEditingFinished: {
                const parsed = control.valueFromText(text, control.locale)
                if (!isNaN(parsed)) {
                    control.value = Math.max(control.from, Math.min(control.to, parsed))
                    control.valueModified()
                }
                text = Qt.binding(() => control.textFromValue(control.value, control.locale))
            }
        }

        ColumnLayout {
            spacing: 1
            Layout.rightMargin: 4
            Layout.alignment: Qt.AlignVCenter

            Button {
                id: upButton
                Layout.preferredWidth: 22
                Layout.preferredHeight: 13
                padding: 0
                autoRepeat: true
                enabled: control.value < control.to

                background: Rectangle {
                    color: upButton.pressed ? Theme.accent : (upButton.hovered ? Theme.surfaceHover : "transparent")
                    radius: 3
                }

                contentItem: Text {
                    text: "▲"
                    font.pixelSize: Theme.scaledFont(8)
                    color: upButton.pressed ? Theme.bg : Theme.textPrimary
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }

                onClicked: {
                    control.increase()
                    control.valueModified()
                }
            }

            Button {
                id: downButton
                Layout.preferredWidth: 22
                Layout.preferredHeight: 13
                padding: 0
                autoRepeat: true
                enabled: control.value > control.from

                background: Rectangle {
                    color: downButton.pressed ? Theme.accent : (downButton.hovered ? Theme.surfaceHover : "transparent")
                    radius: 3
                }

                contentItem: Text {
                    text: "▼"
                    font.pixelSize: Theme.scaledFont(8)
                    color: downButton.pressed ? Theme.bg : Theme.textPrimary
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }

                onClicked: {
                    control.decrease()
                    control.valueModified()
                }
            }
        }
    }
}
