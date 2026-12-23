// /admin/panel: search the people table and flip the «last seen» order.
(() => {
  const body = document.querySelector("[data-rows]");
  const search = document.querySelector("[data-search]");
  const sort = document.querySelector("[data-sort]");
  if (!body || !search || !sort) {
    return;
  }
  const rows = Array.from(body.rows);
  let newestFirst = true;

  search.addEventListener("input", () => {
    const wanted = search.value.trim().toLowerCase();
    for (const row of rows) {
      row.hidden = !row.dataset.text.includes(wanted);
    }
  });

  sort.addEventListener("click", () => {
    newestFirst = !newestFirst;
    const direction = newestFirst ? -1 : 1;
    rows.sort((first, second) => direction * first.dataset.seen.localeCompare(second.dataset.seen));
    body.append(...rows);
    sort.parentElement.setAttribute("aria-sort", newestFirst ? "descending" : "ascending");
  });
})();
