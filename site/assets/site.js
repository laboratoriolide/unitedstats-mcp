// The pages work without this file: tabs become a list and the tools page shows every topic.
const spanish = document.documentElement.lang === "es";
const say = (en, es) => (spanish ? es : en);

// Tabs, from the panels' own titles.
for (const group of document.querySelectorAll(".tabs")) {
  const panels = [...group.querySelectorAll(":scope > .panel")];
  const list = document.createElement("div");
  list.className = "tablist";
  list.setAttribute("role", "tablist");
  const tabs = panels.map((panel) => {
    const tab = document.createElement("button");
    tab.type = "button";
    tab.textContent = panel.dataset.tab;
    tab.id = `tab-${panel.id}`;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", panel.id);
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", tab.id);
    list.append(tab);
    return tab;
  });
  const show = (chosen) => {
    panels.forEach((panel, i) => {
      panel.hidden = i !== chosen;
      tabs[i].setAttribute("aria-selected", i === chosen);
      tabs[i].tabIndex = i === chosen ? 0 : -1;
    });
  };
  tabs.forEach((tab, i) => tab.addEventListener("click", () => show(i)));
  list.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    const next = (tabs.indexOf(document.activeElement) + step + tabs.length) % tabs.length;
    show(next);
    tabs[next].focus();
  });
  group.prepend(list);
  group.classList.add("on");
  const linked = panels.findIndex((panel) => `#${panel.id}` === location.hash);
  show(Math.max(0, linked));
}

for (const block of document.querySelectorAll("pre[data-copy]")) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "copy";
  button.textContent = say("Copy", "Copiar");
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(block.innerText);
      button.textContent = say("Copied", "Copiado");
    } catch {
      getSelection().selectAllChildren(block);
      button.textContent = say("Selected", "Seleccionado");
    }
    setTimeout(() => (button.textContent = say("Copy", "Copiar")), 2000);
  });
  const box = document.createElement("div");
  box.className = "code";
  block.replaceWith(box);
  box.append(block, button);
}

// A link to a tool or a source opens it, and what it is in.
const openLinked = () => {
  const linked = location.hash && document.getElementById(location.hash.slice(1));
  if (!linked) return;
  const closed = [];
  for (let box = linked; box; box = box.parentElement) {
    if (box.tagName === "DETAILS" && !box.open) closed.push(box);
  }
  closed.forEach((box) => (box.open = true));
  if (closed.length) linked.scrollIntoView();
};
addEventListener("hashchange", openLinked);
openLinked();

// The server's search, in unitedstats/core/search.py. tests/test_site.py compares them.
function plain(word) {
  if (word.length > 4 && word.endsWith("ies")) return word.slice(0, -3) + "y";
  if (word.length > 5 && word.endsWith("ches")) return word.slice(0, -2);
  if (word.length > 6 && /(iones|ores|anes|ades|ales)$/.test(word)) return word.slice(0, -2);
  if (word.length > 3 && word.endsWith("s") && !/(ss|us|is)$/.test(word)) return word.slice(0, -1);
  return word;
}

function best(index, question) {
  const text = question.toLowerCase().normalize("NFKD").replace(/\p{M}/gu, "");
  const asked = new Set();
  for (const found of text.match(/[\p{L}\p{N}]{2,}/gu) ?? []) {
    if (index.stop.includes(found)) continue;
    const word = plain(found);
    const key = Object.hasOwn(index.known, word) ? word : word.replace(/a$/, "o");
    const put = Object.hasOwn(index.known, key) ? index.known[key] : [word];
    put.forEach((each) => asked.add(each));
  }
  const scores = index.counts.map(() => 0);
  for (const word of asked) {
    const counts = index.counts.map((count) => (Object.hasOwn(count, word) ? count[word] : 0));
    const holding = counts.filter(Boolean).length;
    const rarity = Math.log(1 + (counts.length - holding + 0.5) / (holding + 0.5));
    counts.forEach((n, i) => {
      scores[i] += (rarity * n * (index.repeat + 1)) / (n + index.norms[i]);
    });
  }
  const least = index.close * Math.max(...scores);
  return scores
    .map((score, i) => [score, i])
    .filter(([score]) => score > 0 && score >= least)
    .sort((a, b) => b[0] - a[0])
    .map(([, i]) => i);
}

// The tools page: a search, a subject and a place, which the address keeps.
const field = document.getElementById("q");
if (field) {
  const index = JSON.parse(document.getElementById("index").textContent);
  const get = (id) => document.getElementById(id);
  const [place, all, results, found, acts] = ["place", "all", "results", "found", "acts"].map(get);
  const topics = [...all.querySelectorAll(".topic")];
  // The index counts the rows as data-n does, whatever their order on the page.
  const rows = [];
  for (const row of document.querySelectorAll(".topic, .gap")) rows[row.dataset.n] = row;
  const subjects = document.querySelector(".subjects");
  const links = [...subjects.querySelectorAll("a")];
  const subjectOf = (link) => new URL(link.href).searchParams.get("subject");
  const language = document.querySelector("header .lang");
  const otherPage = language?.getAttribute("href");
  let subject = "";

  const show = () => {
    const asked = field.value.trim();
    const fits = (row) =>
      row.classList.contains("gap") ||
      ((!subject || row.dataset.subject === subject) &&
        (!place.value || row.dataset.places.split(" ").includes(place.value)));
    const ranked = asked ? best(index, asked).map((i) => rows[i]).filter(fits) : [];
    results.replaceChildren(...ranked.map((row) => row.cloneNode(true)));
    all.hidden = Boolean(asked);
    // On a phone the list of subjects would push the results off the screen.
    subjects.hidden = Boolean(asked && !subject);
    topics.forEach((row) => (row.hidden = !fits(row)));
    for (const group of all.children) group.hidden = !group.querySelector(".topic:not([hidden])");
    const count = asked ? ranked.length : topics.filter(fits).length;
    const filtered = Boolean(asked || subject || place.value);
    const some = found.dataset.some.replace("{n}", count).replace("{all}", topics.length);
    if (!count) found.textContent = found.dataset.none;
    else if (asked) found.textContent = found.dataset.ranked.replace("{n}", count);
    else found.textContent = filtered ? some : some.replace(/^\S+ (?:of|de) /, "");
    acts.hidden = !filtered;
    links.forEach((link) =>
      subjectOf(link) === subject
        ? link.setAttribute("aria-current", "true")
        : link.removeAttribute("aria-current"),
    );
    const kept = new URLSearchParams();
    if (asked) kept.set("q", asked);
    if (subject) kept.set("subject", subject);
    if (place.value) kept.set("place", place.value);
    return kept.size ? `?${kept}` : "";
  };
  const update = () => {
    const address = show();
    history.replaceState(null, "", address || location.pathname);
    if (language) language.setAttribute("href", otherPage + address);
  };

  const given = new URLSearchParams(location.search);
  field.value = given.get("q") ?? "";
  place.value = given.get("place") ?? "";
  // An unknown place in the address leaves the list with nothing chosen.
  if (place.selectedIndex < 0) place.value = "";
  if (links.some((link) => subjectOf(link) === given.get("subject"))) subject = given.get("subject");
  const opened = show();
  if (language) language.setAttribute("href", otherPage + opened);

  field.addEventListener("input", update);
  place.addEventListener("change", update);
  field.form.addEventListener("submit", (event) => {
    event.preventDefault();
    get("covered").scrollIntoView();
  });
  for (const link of links) {
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey) return;
      event.preventDefault();
      subject = subjectOf(link) === subject ? "" : subjectOf(link);
      // A subject replaces the words: both together often leave nothing.
      field.value = "";
      update();
      get("covered").scrollIntoView();
    });
  }
  for (const example of document.querySelectorAll(".tries button")) {
    example.addEventListener("click", () => {
      field.value = example.textContent;
      subject = "";
      update();
    });
  }
  get("clear").addEventListener("click", () => {
    field.value = place.value = subject = "";
    update();
    field.focus();
  });
  const copy = get("link");
  const label = copy.textContent;
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      copy.textContent = say("Copied", "Copiado");
    } catch {
      copy.textContent = say("Copy it from the address bar", "Cópialo de la barra de direcciones");
    }
    setTimeout(() => (copy.textContent = label), 2000);
  });
}

// Home and install: a copy button beside each question to try.
for (const asked of document.querySelectorAll("[data-ask]")) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "ask-copy";
  button.textContent = say("Copy", "Copiar");
  button.setAttribute("aria-label", `${button.textContent}: ${asked.textContent}`);
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(asked.textContent);
      button.textContent = say("Copied", "Copiado");
    } catch {
      getSelection().selectAllChildren(asked);
      button.textContent = say("Selected", "Seleccionado");
    }
    setTimeout(() => (button.textContent = say("Copy", "Copiar")), 2000);
  });
  asked.after(button);
}

// Install: open the commands of the visitor's own system.
if (/Mac/.test(navigator.userAgent)) document.getElementById("tab-mac")?.click();
else if (/X11|Linux x86/.test(navigator.userAgent)) document.getElementById("tab-linux")?.click();
// Charts: one stop for the Tab key, and the arrows go from figure to figure.
for (const chart of document.querySelectorAll(".columns")) {
  const points = [...chart.children];
  points.forEach((point, i) => (point.tabIndex = i === points.length - 1 ? 0 : -1));
  chart.addEventListener("keydown", (event) => {
    const now = points.indexOf(document.activeElement);
    const next = { ArrowRight: now + 1, ArrowLeft: now - 1, Home: 0, End: points.length - 1 }[event.key];
    if (!points[next]) return;
    event.preventDefault();
    points[now].tabIndex = -1;
    points[next].tabIndex = 0;
    points[next].focus();
  });
}
