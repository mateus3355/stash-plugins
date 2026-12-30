// JDownloader Event Scripter - trigger: "Archive extraction finished"
// Extraction runs after "Package Finished", so the extracted files get their own scan.
var links = archive.getDownloadLinks();
var pkg = links && links.length ? links[0].getPackage() : null;
if (stashEnabled(pkg)) {
    var f = archive.getExtractToFolder();
    sendToStash(f && f.getPath ? f.getPath() : String(f), pkg);
}
