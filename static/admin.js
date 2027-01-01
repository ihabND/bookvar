const $ = selector => document.querySelector(selector);
const make = (tag, text = "", props = {}) => Object.assign(document.createElement(tag), {textContent: text}, props);
const number = value => value.toLocaleString("en");
const STEPS = ["Short sentences", "Modern words", "Who is “he” or “she”", "Summaries", "Character notes"];

async function call(method, url, body) {
  const response = await fetch(`/api/admin/${url}`, {method, headers: {"Content-Type": "application/json"}, body: body && JSON.stringify(body)});
  const answer = await response.json();
  if (!response.ok) {
    const text = typeof answer.detail === "string" ? answer.detail : "Something is missing. Each person needs a short name and at least one spelling.";
    throw Object.assign(new Error(text), {status: response.status});
  }
  return answer;
}

// ---------- Which AI ----------

const model = () => $("#models :checked").value;
$(`#models [value="${localStorage.getItem("model") || "claude"}"]`).checked = true;
$("#models").onchange = () => { localStorage.setItem("model", model()); shown.clear(); showBooks(); own.text.oninput(); };

// rough: the first two numbers come from Alice and Crime and Punishment, the one for Ollama is a guess
function estimate(words) {
  const time = minutes => minutes < 90 ? `${Math.max(1, Math.round(minutes))} ${minutes < 1.5 ? "minute" : "minutes"}` : `${Math.round(minutes / 60)} hours`;
  return model() === "claude" ? `about ${time(words / 5000)} and ${Math.max(1, Math.round(words / 4500))}% of your 5-hour limit`
    : `about ${time(words / 90)} and is free`;
}

// ---------- Add a book ----------

$("#search").onsubmit = event => { event.preventDefault(); search(); };

async function search() {
  const results = $("#results"), text = $("#search").text.value;
  try {
    const found = await call("GET", `search?${new URLSearchParams({text})}`);
    results.replaceChildren(...(found.length ? found.map(makeResult) : [make("p", "Nothing found. Only English books are listed.", {className: "muted"})]));
  } catch (error) {
    if (error.status !== 404) return results.replaceChildren(make("p", error.message));
    const button = make("button", "Download the list of books (6 MB, once)");
    button.onclick = async () => {
      button.disabled = true;
      button.textContent = "Downloading… this takes about a minute";
      try { await call("POST", "catalog"); search(); } catch { button.disabled = false; button.textContent = "That didn’t work. Try again"; }
    };
    results.replaceChildren(make("p", "To search, this computer needs Project Gutenberg’s list of all its books."), button);
  }
}

function makeResult(book) {
  const row = make("div", "", {className: "result"}), names = make("div");
  names.append(make("b", book.title), make("small", `${book.author || "Unknown author"} · number ${book.id}`));
  const isAdded = books.some(b => b.id === book.id);
  const button = make("button", isAdded ? "Added" : "Add", {disabled: isAdded, ariaLabel: `Add ${book.title}`});
  button.onclick = async () => { button.disabled = true; button.textContent = "Added"; await prepare(book.id, true); };
  row.append(names, button);
  return row;
}

const own = $("#own form");
own.text.oninput = () => {
  const words = own.text.value.split(/\s+/).filter(Boolean).length;
  $("#own-size").textContent = words ? `${number(words)} words. Preparing it takes ${estimate(words)}.` : "";
};
own.onsubmit = async event => {
  event.preventDefault();
  const button = own.querySelector("button");
  button.disabled = true;
  try {
    const {title, author, text} = Object.fromEntries(new FormData(own));
    const {id} = await call("POST", "texts", {title, author, text, public: own.public.checked});
    own.reset();
    $("#own-size").textContent = "Added. It is in the list below, and its characters are being looked for.";
    await prepare(id, true);
  } catch (error) { $("#own-size").textContent = error.message; }
  button.disabled = false;
};

// ---------- Books ----------

let books = [], timer;
const shown = new Map();  // the card of each book, and what it was made from

const act = async action => {
  $("#problem").hidden = true;
  try { await action(); } catch (error) { $("#problem").textContent = error.message; $("#problem").hidden = false; }
  await showBooks();
};
const prepare = (id, only_characters = false) => act(() => call("POST", `books/${id}/prepare`, {model: model(), only_characters}));

function describe(book) {
  const step = book.step ? `Step ${book.step} of 5: ${STEPS[book.step - 1]}, ${number(book.done)} of ${number(book.total)}` : "";
  return {
    ready: "Ready to read",
    waiting: "Waiting for the book before it",
    running: step || (book.has_characters ? "Reading the book" : "Reading the book and finding its characters"),
    characters: "Characters found. Check them, then prepare the book.",
    stopped: book.message || (step ? `Stopped at step ${book.step} of 5. Finished work is kept.` : "Not prepared yet"),
  }[book.state];
}

function makeCard(book, index) {
  const card = make("article"), names = make("div", "", {className: "names"}), actions = make("div", "", {className: "actions"});
  names.append(make("h2", book.title), make("p", book.author));
  if (book.words) names.append(make("p", `${number(book.chapters)} ${book.chapters === 1 ? "chapter" : "chapters"}, ${number(book.words)} words`, {className: "muted"}));
  card.append(make("div", book.title[0], {className: `cover cover-${index % 5}`, ariaHidden: "true"}), names);

  const isBusy = book.state === "running" || book.state === "waiting";
  const status = make("div", "", {className: "status"});
  status.append(make("p", "", {className: "text"}));
  if (book.state === "running") status.append(make("progress", "", {max: 1, ariaLabel: `Progress of ${book.title}`}));
  for (const warning of isBusy ? [] : book.warnings) status.append(make("p", warning, {className: "muted"}));
  const main = {characters: "Prepare", stopped: book.has_characters ? "Continue" : "Find characters"}[book.state];
  if (main && book.has_characters) status.append(make("p", `Takes ${estimate(book.words)}. Less if a part of it is already done.`, {className: "muted"}));

  const add = (text, onclick, className = "") => actions.append(make("button", text, {onclick, className, ariaLabel: `${text}: ${book.title}`}));
  if (main) add(main, () => prepare(book.id, !book.has_characters), "primary");
  if (book.readable) actions.append(make("a", "Read", {href: `reader.html?book=${book.id}`, className: "button"}));
  if (book.readable && !isBusy) add("Export book file", event => act(() => exportBook(book, event.target)));
  if (book.has_characters && !isBusy) add("Characters", () => act(() => editCharacters(book)));
  if (isBusy) add("Stop", () => act(() => call("POST", `books/${book.id}/stop`)));
  else add("Delete", () => askToDelete(book));
  card.append(status, actions);
  return card;
}

// A file with which other people can read the book without AI.
async function exportBook(book, button) {
  button.disabled = true;
  button.textContent = "Exporting… a long novel takes a minute";
  let response;
  try { response = await fetch(`/api/admin/books/${book.id}/export`, {method: "POST"}); }
  finally { button.disabled = false; button.textContent = "Export book file"; }
  if (!response.ok) throw new Error((await response.json()).detail);
  const url = URL.createObjectURL(await response.blob());
  make("a", "", {href: url, download: `${book.title.replace(/[\\/:*?"<>|]/g, "")}.bookvar`}).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function update(card, book) {
  card.querySelector(".text").textContent = describe(book);
  const bar = card.querySelector("progress");
  if (!bar) return;
  if (book.step) bar.value = (book.step - 1 + (book.total ? book.done / book.total : 1)) / 5;
  else bar.removeAttribute("value");
}

async function showBooks() {
  clearTimeout(timer);
  try { books = await call("GET", "books"); } catch { timer = setTimeout(showBooks, 5000); return; }
  const cards = books.map((book, index) => {
    // the numbers change all the time, so they don't make a new card: that would take the focus from the buttons
    const key = JSON.stringify({...book, step: 0, done: 0, total: 0, index}), old = shown.get(book.id);
    const card = old?.key === key ? old.card : makeCard(book, index);
    shown.set(book.id, {key, card});
    update(card, book);
    return card;
  });
  const list = $("#books");
  if (cards.length !== list.children.length || cards.some((card, i) => list.children[i] !== card))
    list.replaceChildren(...(cards.length ? cards : [make("p", "No books yet. Search for one above.")]));
  if (books.some(b => b.state === "running" || b.state === "waiting")) timer = setTimeout(showBooks, 2000);
}

function askToDelete(book) {
  const dialog = $("#delete");
  $("#delete-title").textContent = `Delete ${book.title}?`;
  dialog.returnValue = "";
  dialog.onclose = () => { if (dialog.returnValue === "delete") act(async () => {
    await call("DELETE", `books/${book.id}`);
    localStorage.removeItem(`position:${book.id}`);  // the next pasted text can get this number
  }); };
  dialog.showModal();
}

// ---------- Characters ----------

function makePerson(person, uses = {}) {
  const row = make("tr", "", {person}), cell = (element, name) => { element.ariaLabel = name; const td = make("td"); td.append(element); row.append(td); return element; };
  row.nameField = cell(make("input", "", {value: person.name}), "Short name");
  row.fullField = cell(make("input", "", {value: person.full_name}), "Full name");
  row.genderField = cell(make("select"), "He or she");
  for (const [value, text] of [["m", "he"], ["f", "she"], ["", "unclear"]]) row.genderField.append(make("option", text, {value}));
  row.genderField.value = person.gender;
  row.formsField = cell(make("input", "", {value: person.forms.join(", "), title: person.forms.map(f => `${f}: ${number(uses[f] ?? 0)} times`).join("\n")}), "Also called");
  cell(make("button", "Remove", {type: "button", onclick: () => row.remove()}), `Remove ${person.name || "this person"}`);
  return row;
}

async function editCharacters(book) {
  const {characters, uses} = await call("GET", `books/${book.id}/characters`), dialog = $("#characters"), body = dialog.querySelector("tbody");
  $("#characters-title").textContent = `Characters in ${book.title}`;
  $("#characters-problem").textContent = "";
  body.replaceChildren(...characters.map(person => makePerson(person, uses)));
  $("#add-person").onclick = () => {
    const row = makePerson({id: "", name: "", full_name: "", gender: "", forms: []});
    body.append(row);
    row.nameField.focus();
  };
  $("#save-characters").onclick = async () => {
    const list = [...body.children].map(row => ({
      id: row.person.id, name: row.nameField.value.trim(), full_name: row.fullField.value.trim(), gender: row.genderField.value,
      forms: [...new Set(row.formsField.value.split(",").map(f => f.trim()).filter(Boolean))]}));
    try {
      const {unused} = await call("PUT", `books/${book.id}/characters`, list);
      dialog.close();
      const parts = [];
      if (book.state === "ready") parts.push("Saved. The book uses the new characters once you prepare it again; only the changed questions are asked.");
      if (unused.length) parts.push(`Not found in the book: ${unused.join(", ")}.`);
      $("#problem").textContent = parts.join(" ");
      $("#problem").hidden = !parts.length;
      if (book.state === "ready") $("#problem").append(" ", make("button", "Prepare again", {onclick: () => prepare(book.id)}));
      showBooks();
    } catch (error) { $("#characters-problem").textContent = error.message; }
  };
  dialog.showModal();
}

showBooks();
