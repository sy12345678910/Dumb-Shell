function project(w) {
    if (!w) return null;
    var d = null;
    try {
        if (w.desktops && w.desktops.length) d = w.desktops[0].id;
        else if (w.desktop) d = w.desktop.id;
    } catch (e) {}
    return {
        id: String(w.internalId || ""),
        app_id: String(w.resourceClass || w.resourceName || ""),
        title: String(w.caption || ""),
        desktop_id: d || "",
        is_focused: !!w.active,
        is_fullscreen: !!w.fullscreen,
        minimized: !!w.minimized,
        pid: (typeof w.pid === "number") ? w.pid : 0
    };
}
function allWindows() {
    return typeof workspace.windowList === "function"
        ? workspace.windowList()
        : workspace.clientList();
}
function send(event) {
    callDBus("%(dest)s", "%(path)s", "%(iface)s", "Report",
             JSON.stringify({kind: "event", event: event}));
}
workspace.windowAdded.connect(function (w) {
    send({event_type: "window", window_id: String(w.internalId || "")});
});
workspace.windowRemoved.connect(function (w) {
    send({event_type: "window", window_id: String(w.internalId || "")});
});
workspace.windowActivated.connect(function (w) {
    send({event_type: "window", window_id: String(w.internalId || "")});
});
workspace.desktopsChanged.connect(function () {
    send({event_type: "workspace"});
});
workspace.currentDesktopChanged.connect(function () {
    send({event_type: "workspace"});
});
