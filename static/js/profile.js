// Click-to-sort for leaderboard and profile tables.
document.querySelectorAll("#sortTable").forEach(table => {
  const headers = table.querySelectorAll("th");
  headers.forEach((th, i) => {
    th.style.cursor = "pointer";
    th.title = "Click to sort";
    let ascending = false;
    th.addEventListener("click", () => {
      ascending = !ascending;
      const tbody = table.querySelector("tbody");
      const rows = [...tbody.querySelectorAll("tr")];
      rows.sort((a, b) => {
        const av = (a.children[i]?.textContent || "").trim();
        const bv = (b.children[i]?.textContent || "").trim();
        const an = parseFloat(av.replace("%", ""));
        const bn = parseFloat(bv.replace("%", ""));
        if (!Number.isNaN(an) && !Number.isNaN(bn)) return ascending ? an - bn : bn - an;
        return ascending ? av.localeCompare(bv) : bv.localeCompare(av);
      });
      rows.forEach(row => tbody.appendChild(row));
      headers.forEach(h => (h.textContent = h.textContent.replace(/ [▲▼]$/, "")));
      th.textContent = `${th.textContent} ${ascending ? "▲" : "▼"}`;
    });
  });
});
