pragma Singleton
import QtQuick

QtObject {
    property bool isDark: true
    property real fontScale: 1.0
    property string fontFamily: "System Default"
    readonly property string resolvedFontFamily: fontFamily === "System Default" ? "" : fontFamily
    readonly property int panelHeight: 44

    property color bg: isDark ? "#0D1117" : "#F3F4F6"
    property color surface: isDark ? "#161B22" : "#FFFFFF"
    property color surfaceHover: isDark ? "#21262D" : "#E5E7EB"
    property color border: isDark ? "#30363D" : "#D1D5DB"
    property color textPrimary: isDark ? "#F0F6FC" : "#111827"
    property color textSecondary: isDark ? "#8B949E" : "#6B7280"
    property color accent: isDark ? "#58A6FF" : "#2563EB"
    property color accentHover: isDark ? "#79C0FF" : "#1D4ED8"
    property color textOnAccent: isDark ? "#0D1117" : "#FFFFFF"
    property color danger: isDark ? "#F85149" : "#CF222E"
    property color dangerHover: isDark ? "#DA3633" : "#A40E26"
    property color textOnDanger: "#FFFFFF"

    function applyAccentPreset(colors) {
        if (!colors)
            return
        accent = isDark ? colors[1] : colors[0]
        accentHover = isDark ? colors[3] : colors[2]
    }

    function scaledFont(baseSize) {
        return baseSize * fontScale
    }

    Behavior on bg { ColorAnimation { duration: 250 } }
    Behavior on surface { ColorAnimation { duration: 250 } }
    Behavior on surfaceHover { ColorAnimation { duration: 250 } }
    Behavior on border { ColorAnimation { duration: 250 } }
    Behavior on textPrimary { ColorAnimation { duration: 250 } }
    Behavior on textSecondary { ColorAnimation { duration: 250 } }
    Behavior on accent { ColorAnimation { duration: 250 } }
    Behavior on accentHover { ColorAnimation { duration: 250 } }
    Behavior on fontScale { NumberAnimation { duration: 250 } }

    function icon(name) {
        return Qt.resolvedUrl("../icons/" + name + ".svg")
    }
}
