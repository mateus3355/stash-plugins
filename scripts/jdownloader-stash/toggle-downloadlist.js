// JDownloader Event Scripter - trigger: "Downloadlist Contextmenu Button Pressed"
// Right-click packages/links -> "Toggle Stash": flips whether they go to Stash by writing
// "#stash" / "#nostash" into the package Comment (overrides the "/stash/" folder rule).
if (typeof name === "undefined" || /stash/i.test(String(name))) {
    var pkgs = [], seen = {}, i;
    var add = function (p) { if (p && !seen[p.getUUID()]) { seen[p.getUUID()] = 1; pkgs.push(p); } };
    var ps = dlSelection.getPackages(), ls = dlSelection.getLinks();
    for (i = 0; i < ps.length; i++) add(ps[i]);
    for (i = 0; i < ls.length; i++) add(ls[i].getPackage());
    var turnOn = false;
    for (i = 0; i < pkgs.length; i++) if (!stashEnabled(pkgs[i])) turnOn = true;
    for (i = 0; i < pkgs.length; i++) setTag(pkgs[i], turnOn);
}
