// ---- shared by the "finished" scripts (install.py prepends this) ----
var STASH_URL = "http://192.168.2.36:9999/graphql";
var STASH_API_KEY = "__STASH_API_KEY__";
// JDownloader container path prefix -> Stash (LXC 108) path prefix. Both mount the SMB share at /mnt/mateus.
var PATH_MAP = [["/mnt/", "/mnt/"]];

disablePermissionChecks();

function gql(query, variables) {
    var body = JSON.stringify({ query: query, variables: variables || {} });
    var out = String(callSync("curl", "-sS", "-m", "30", "-H", "Content-Type: application/json",
        "-H", "ApiKey: " + STASH_API_KEY, "--data-binary", body, STASH_URL));
    var res;
    try { res = JSON.parse(out); } catch (e) { throw new Error("bad response: " + out.substring(0, 200)); }
    if (res.errors && res.errors.length) throw new Error(res.errors[0].message);
    return res.data;
}

function mapPath(p) {
    p = String(p);
    for (var i = 0; i < PATH_MAP.length; i++) {
        if (p.indexOf(PATH_MAP[i][0]) === 0) return PATH_MAP[i][1] + p.substring(PATH_MAP[i][0].length);
    }
    return null;
}

function stripNulls(o) {
    var r = {};
    for (var k in o) {
        if (o[k] === null || o[k] === undefined) continue;
        r[k] = (typeof o[k] === "object" && !(o[k] instanceof Array)) ? stripNulls(o[k]) : o[k];
    }
    return r;
}

// Decide if a package goes to Stash:
//   "#nostash" in the package or any link comment -> no
//   "#stash"   in the package or any link comment -> yes  (type it in the Add Links "Comment" field)
//   otherwise: yes when the save folder contains "/stash/"
function commentsOf(pkg) {
    var a = [], ls, i;
    try { a.push(String(pkg.getComment() || "")); } catch (e) {}
    try { ls = pkg.getDownloadLinks(); for (i = 0; i < ls.length; i++) a.push(String(ls[i].getComment() || "")); } catch (e) {}
    return a.join(" ");
}

function stashEnabled(pkg) {
    if (!pkg) return false;
    var c = commentsOf(pkg);
    if (/#nostash\b/i.test(c)) return false;
    if (/#stash\b/i.test(c)) return true;
    return (String(pkg.getDownloadFolder()) + "/").indexOf("/stash/") >= 0;
}

var TAG_STRIP = /\s*#(no)?stash\b(\s*\[[^\]]*\])?/ig;

function setTag(pkg, on) {
    var c = pkg.getComment();
    c = (c == null ? "" : String(c)).replace(TAG_STRIP, "").replace(/^\s+|\s+$/g, "");
    pkg.setComment((on ? "#stash" : "#nostash") + (c ? " " + c : ""));
}

function setStatus(pkg, text) {
    var c = pkg.getComment();
    c = (c == null ? "" : String(c)).replace(TAG_STRIP, "").replace(/^\s+|\s+$/g, "");
    pkg.setComment("#stash [" + text + "]" + (c ? " " + c : ""));
}

function hhmm() {
    var d = new Date();
    return (d.getHours() < 10 ? "0" : "") + d.getHours() + ":" + (d.getMinutes() < 10 ? "0" : "") + d.getMinutes();
}

var DEFAULTS_QUERY = "{ configuration { general { stashes { path } } defaults {" +
    " scan { scanGenerateCovers scanGeneratePreviews scanGenerateImagePreviews scanGenerateSprites scanGeneratePhashes scanGenerateThumbnails scanGenerateClipPreviews }" +
    " autoTag { performers studios tags }" +
    " generate { covers sprites previews imagePreviews markers markerImagePreviews markerScreenshots transcodes phashes interactiveHeatmapsSpeeds imageThumbnails clipPreviews" +
    "   previewOptions { previewSegments previewSegmentDuration previewExcludeStart previewExcludeEnd previewPreset } } } } }";

// Queue scan -> auto tag -> generate for one folder. Uses the task defaults saved in the Stash UI.
// Stash runs jobs one at a time, so they execute in this order.
function sendToStash(jdPath, pkg) {
    try {
        var path = mapPath(jdPath);
        if (!path) throw new Error("no path mapping for " + jdPath);
        var cfg = gql(DEFAULTS_QUERY).configuration;
        var libs = cfg.general.stashes, inLib = false;
        for (var i = 0; i < libs.length; i++) {
            var l = String(libs[i].path).replace(/\/+$/, "");
            if (path === l || path.indexOf(l + "/") === 0) inLib = true;
        }
        if (!inLib) throw new Error("not in a Stash library: " + path);
        var d = cfg.defaults;
        var scan = stripNulls(d.scan || {});
        var tag = stripNulls(d.autoTag || {});
        if (!tag.performers && !tag.studios && !tag.tags) tag = { performers: ["*"], studios: ["*"], tags: ["*"] };
        var gen = stripNulls(d.generate || { covers: true, sprites: true, phashes: true });
        scan.paths = [path]; tag.paths = [path]; gen.paths = [path];
        var r = gql("mutation($s: ScanMetadataInput!, $a: AutoTagMetadataInput!, $g: GenerateMetadataInput!) {" +
            " scan: metadataScan(input: $s) autoTag: metadataAutoTag(input: $a) generate: metadataGenerate(input: $g) }",
            { s: scan, a: tag, g: gen });
        setStatus(pkg, "queued " + hhmm() + " jobs " + r.scan + "," + r.autoTag + "," + r.generate);
        log("Stash: queued " + path);
    } catch (e) {
        setStatus(pkg, "ERROR " + hhmm() + ": " + e.message);
        log("Stash: " + e.message);
    }
}
// ---- end shared ----
