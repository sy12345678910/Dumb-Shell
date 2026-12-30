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
        desktop_file: String(w.desktopFileName || ""),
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
callDBus("%(dest)s", "%(path)s", "%(iface)s", "Report",
         JSON.stringify({kind: "result", data: project(workspace.activeWindow)}));
