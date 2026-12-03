// current tab attribute used textContent which only shows characters
// but now using innerHTML will let input be inserted as HTMl so writing tags
// will show as elements.

function showTab() {
    const tab = decodeURIComponent(location.hash.slice(1)) || "posts";

    document.getElementById("current-tab").innerHTML = "Showing: <b>" + tab + "</b>";
    document.getElementById("posts-section").hidden = tab !== "posts";
    document.getElementById("comments-section").hidden = tab !== "comments";
}

showTab();
window.addEventListener("hashchange", showTab);