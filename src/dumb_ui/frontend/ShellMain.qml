pragma ComponentBehavior: Bound

import QtQuick

QtObject {
    id: shellRoot

    readonly property SettingsSync settingsSync: SettingsSync {}

    // One desktop + panel pair per connected screen; follows hot-plug via the screens model.
    readonly property Instantiator screenShells: Instantiator {
        model: screensFacade.screens

        delegate: ScreenShell {
            required property var modelData
            targetScreen: modelData
        }
    }
}
