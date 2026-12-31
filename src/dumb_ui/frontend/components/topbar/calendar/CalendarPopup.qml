pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import themes
import topbar

ShellPopup {
    id: popup
    width: 224
    padding: 10
    property date today: new Date()
    property int displayMonth: today.getMonth()
    property int displayYear: today.getFullYear()
    readonly property var calendarLocale: Qt.locale(localization.locale)

    onOpened: {
        today = new Date()
        displayMonth = today.getMonth()
        displayYear = today.getFullYear()
    }

    function changeMonth(delta) {
        var newMonth = displayMonth + delta
        if (newMonth < 0) {
            displayMonth = 11
            displayYear--
        } else if (newMonth > 11) {
            displayMonth = 0
            displayYear++
        } else {
            displayMonth = newMonth
        }
    }

    background: Rectangle {
        color: Theme.surface !== undefined ? Theme.surface : "#1e1e24"
        border.color: Theme.border !== undefined ? Theme.border : "#33333d"
        border.width: 1
        radius: 10
    }

    contentItem: ColumnLayout {
        spacing: 6

        CalendarHeader {
            Layout.fillWidth: true
            showTodayBtn: popup.displayMonth !== popup.today.getMonth() || popup.displayYear !== popup.today.getFullYear()
            titleText: {
                var str = popup.calendarLocale.monthName(popup.displayMonth, Locale.LongFormat) + " " + popup.displayYear
                return str.charAt(0).toUpperCase() + str.slice(1)
            }

            onPrevClicked: popup.changeMonth(-1)
            onNextClicked: popup.changeMonth(1)
            onTodayClicked: {
                popup.displayMonth = popup.today.getMonth()
                popup.displayYear = popup.today.getFullYear()
            }
        }

        DayOfWeekRow {
            locale: grid.locale
            Layout.fillWidth: true
            spacing: 2

            delegate: Text {
                required property string shortName
                text: shortName
                color: Theme.textPrimary
                opacity: 0.5
                font.pixelSize: Theme.scaledFont(10)
                font.bold: true
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
        }

        MonthGrid {
            id: grid
            month: popup.displayMonth
            year: popup.displayYear
            locale: popup.calendarLocale
            Layout.fillWidth: true
            spacing: 2

            delegate: CalendarDayCell {
                required property var model
                dayNumber: model.day
                isCurrentMonth: model.month === grid.month
                isToday: model.day === popup.today.getDate() &&
                        model.month === popup.today.getMonth() &&
                        model.year === popup.today.getFullYear()
            }
        }
    }
}
