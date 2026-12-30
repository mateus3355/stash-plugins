// JDownloader Event Scripter - trigger: "Package Finished"
if (stashEnabled(package)) {
    sendToStash(package.getDownloadFolder(), package);
}
