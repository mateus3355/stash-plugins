// Offline test of the decision/tag logic: node test-logic.js (needs common.js next to it)
var src = require("fs").readFileSync(__dirname + "/common.js", "utf8");
src = src.substring(src.indexOf("function commentsOf"), src.indexOf("function hhmm"));
eval(src);
function P(c, f, lc) { return { getComment: function () { return c; }, getDownloadFolder: function () { return f; },
    getDownloadLinks: function () { return [{ getComment: function () { return lc; } }]; }, setComment: function (x) { c = x; } }; }
var fail = 0;
[[null, "/output/mateus/stash/1/A", null, true], [null, "/output/mateus/other/x", null, false],
 ["#nostash", "/output/mateus/stash/1/A", null, false], [null, "/output/x", "#stash", true],
 ["hi", "/output/mateus/stash", null, true], [null, "/output/mateus/stashy/a", null, false],
 [null, "/output/mateus/stash/1/A", "#nostash", false]].forEach(function (t) {
    var ok = stashEnabled(P(t[0], t[1], t[2])) === t[3]; if (!ok) fail++;
    console.log(ok ? "PASS" : "FAIL", JSON.stringify(t));
});
var p = P("#stash [queued 10:00 jobs 1,2,3] hi", "/x", null);
setTag(p, false); console.log(p.getComment()); setTag(p, true); console.log(p.getComment());
setStatus(p, "queued 11:00 jobs 4,5,6"); console.log(p.getComment());
process.exit(fail ? 1 : 0);
