pragma Singleton
import QtQuick

QtObject {
    property bool isDark: true
    property real fontScale: 1.0
    property string fontFamily: "System Default"
    readonly property string resolvedFontFamily: fontFamily === "System Default" ? "" : fontFamily

    property color bg: isDark ? "#0D1117" : "#F3F4F6"
    property color surface: isDark ? "#161B22" : "#FFFFFF"
    property color surfaceHover: isDark ? "#21262D" : "#E5E7EB"
    property color border: isDark ? "#30363D" : "#D1D5DB"
    property color textPrimary: isDark ? "#F0F6FC" : "#111827"
    property color textSecondary: isDark ? "#8B949E" : "#6B7280"
    property color accent: isDark ? "#58A6FF" : "#2563EB"
    property color accentHover: isDark ? "#79C0FF" : "#1D4ED8"

    readonly property var accentPresets: ({
        "blue": { light: "#2563EB", dark: "#58A6FF", hoverLight: "#1D4ED8", hoverDark: "#79C0FF" },
        "dark_blue": { light: "#1F6FEB", dark: "#1F6FEB", hoverLight: "#3B82F6", hoverDark: "#3B82F6" },
        "crimson": { light: "#DC2626", dark: "#DA3633", hoverLight: "#B91C1C", hoverDark: "#F85149" },
        "orange": { light: "#D97706", dark: "#D29922", hoverLight: "#B45309", hoverDark: "#E3B341" },
        "emerald": { light: "#059669", dark: "#238636", hoverLight: "#047857", hoverDark: "#2EA043" },
        "pink": { light: "#DB2777", dark: "#DB61A2", hoverLight: "#BE185D", hoverDark: "#EE69AC" },
        "purple": { light: "#7C3AED", dark: "#8957E5", hoverLight: "#6D28D9", hoverDark: "#A371F7" },
        "teal": { light: "#0D9488", dark: "#1F6FEB", hoverLight: "#0F766E", hoverDark: "#388BFD" }
    })

    function applyAccentPreset(presetName) {
        if (accentPresets[presetName]) {
            accent = isDark ? accentPresets[presetName].dark : accentPresets[presetName].light
            accentHover = isDark ? accentPresets[presetName].hoverDark : accentPresets[presetName].hoverLight
        }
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
