pragma Singleton
import QtQuick

QtObject {
    property bool isDark: true

    property color bg: isDark ? "#0D1117" : "#F3F4F6"
    property color surface: isDark ? "#161B22" : "#FFFFFF"
    property color surfaceHover: isDark ? "#21262D" : "#E5E7EB"
    property color border: isDark ? "#30363D" : "#D1D5DB"
    property color textPrimary: isDark ? "#F0F6FC" : "#111827"
    property color textSecondary: isDark ? "#8B949E" : "#6B7280"
    property color accent: isDark ? "#58A6FF" : "#2563EB"
    property color accentHover: isDark ? "#79C0FF" : "#1D4ED8"

    Behavior on bg { ColorAnimation { duration: 250 } }
    Behavior on surface { ColorAnimation { duration: 250 } }
    Behavior on surfaceHover { ColorAnimation { duration: 250 } }
    Behavior on border { ColorAnimation { duration: 250 } }
    Behavior on textPrimary { ColorAnimation { duration: 250 } }
    Behavior on textSecondary { ColorAnimation { duration: 250 } }
    Behavior on accent { ColorAnimation { duration: 250 } }
    Behavior on accentHover { ColorAnimation { duration: 250 } }
    
    function icon(name) {
        return Qt.resolvedUrl("../icons/" + name + ".svg")
    }
}
