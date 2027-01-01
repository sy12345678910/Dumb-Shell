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
var wid = "%(wid)s";
var op = "%(op)s";
var arg = "%(arg)s";
var win = null;
allWindows().forEach(function (w) {
    if (String(w.internalId || "") === wid) win = w;
});
if (wid === "") win = workspace.activeWindow;
function report(kind, data) {
    callDBus("%(dest)s", "%(path)s", "%(iface)s", "Report",
             JSON.stringify({kind: kind, data: data}));
}
if (!win) { report("error", "window not found"); }
else {
    try {
        if (op === "focus") {
            workspace.activeWindow = win;
            report("ok", null);
        }
        else if (op === "close") { win.closeWindow(); report("ok", null); }
        else if (op === "fullscreen") { win.fullscreen = !win.fullscreen; report("ok", null); }
        else if (op === "move") {
            var desk = null;
            workspace.desktops.forEach(function (d) {
                if (String(d.id) === arg) desk = d;
            });
            if (!desk) report("error", "desktop not found");
            else { win.desktops = [desk]; report("ok", null); }
        } else report("error", "unknown op");
    } catch (e) { report("error", String(e)); }
}
