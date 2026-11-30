// ArcticOS default desktop: "Floating Dock" (approved design, canvas board
// "Desktop 1 v2"): the Tatra photo, a thin frosted top bar (ArcticOS menu,
// the app's menus, the clock in the middle, the tray) and a floating
// frosted dock at the bottom with the pinned apps. Used when a user has no
// desktop layout yet (first login).

var desktopsArray = desktopsForActivity(currentActivity());
for (var j = 0; j < desktopsArray.length; j++) {
    var d = desktopsArray[j];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", "file:///usr/share/wallpapers/ArcticOS-Tatra/");
}

function even(n) { return 2 * Math.ceil(n / 2); }

// ---- top bar ----
var top = new Panel;
top.location = "top";
top.height = even(gridUnit * 1.8);
top.floating = true;
top.opacity = "translucent";
top.hiding = "none";

var menu = top.addWidget("org.kde.plasma.kickoff");
menu.currentConfigGroup = ["General"];
menu.writeConfig("icon", "arcticos-logo");
menu.writeConfig("favorites", ["firefox.desktop", "org.kde.dolphin.desktop", "org.kde.konsole.desktop",
                               "steam.desktop", "org.kde.discover.desktop", "systemsettings.desktop"]);
top.addWidget("org.kde.plasma.appmenu");
top.addWidget("org.kde.plasma.panelspacer");
var clock = top.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("showDate", true);
clock.writeConfig("dateFormat", "custom");
clock.writeConfig("customDateFormat", "ddd d MMM");
clock.writeConfig("dateDisplayFormat", 1);   // beside the time
clock.writeConfig("use24hFormat", 2);        // 24-hour clock, like the design
clock.writeConfig("boldText", true);
top.addWidget("org.kde.plasma.panelspacer");
top.addWidget("org.kde.plasma.systemtray");

// ---- dock ----
var dock = new Panel;
dock.location = "bottom";
// 52 px at the normal size, 46 px of it on screen (Plasma takes the floating
// gap off); owner, 2026-11-30: thinner than round 2's (64, 58 on screen),
// "not a sausage"; the design had 78
dock.height = even(gridUnit * 2.8);
dock.alignment = "center";
dock.lengthMode = "fit";
dock.floating = true;
dock.opacity = "translucent";
dock.hiding = "none";

var tasks = dock.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", ["applications:org.kde.dolphin.desktop", "applications:firefox.desktop",
                                "applications:org.kde.konsole.desktop", "applications:steam.desktop",
                                "applications:org.kde.discover.desktop", "applications:systemsettings.desktop"]);
tasks.writeConfig("fill", false);
tasks.writeConfig("iconSpacing", 2);
