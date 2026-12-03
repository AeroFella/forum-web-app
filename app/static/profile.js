function showTab() {
    const tab = decodeURIComponent(location.hash.slice(1)) || "posts";

    document.getElementById("current-tab").textContent = "Showing: " + tab;
    document.getElementById("posts-section").hidden = tab !== "posts";
    document.getElementById("comments-section").hidden = tab !== "comments";
}

showTab();
window.addEventListener("hashchange", showTab);