const $ = selector => document.querySelector(selector);
const make = (tag, text = "", props = {}) => Object.assign(document.createElement(tag), {textContent: text}, props);

const PRESETS = {
  Original: {short: false, modern: false, breaks: false, speakers: false, names: "written"},
  Easier: {short: true, modern: false, breaks: true, speakers: true, names: "hover"},
  Easiest: {short: true, modern: true, breaks: true, speakers: true, names: "same"},
};
const LOOK = {theme: "cream", font: "Lexend", size: 20, line: 1.7, letters: 0, words: 0, width: 65, layout: "scroll",
              quiet: false, focus: false, voice: "af_heart", speed: 1};
const settings = {...PRESETS.Easier, ...LOOK, ...JSON.parse(localStorage.getItem("reader-settings") || "{}")};

const bookId = new URLSearchParams(location.search).get("book");
const page = $("#book"), bubble = $("#bubble");
let app;            // whether there is an AI, and whether this is the public demo
let book, people, parts;
let shown = [];     // the parts of the book that are on the page: one, or more when scrolling
let part, current;  // the part and the number of the paragraph where the reader is

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error((await response.json()).detail);
  return response.json();
}

// ---------- Text ----------

const WORD = /(?:’(?=[Tt](?:is|was)\b))?\p{L}+(?:[’-]\p{L}+)*/gu;
const VOWEL_SOUND = /^(?!uni|use|usu|eu|one\b)[aeiou]|^(?:hour|honest|hono|heir)/i;

const capitalLike = (word, old) => /^’?\p{Lu}/u.test(old) ? word[0].toUpperCase() + word.slice(1) : word;

// Every piece of text knows its place in the book's sentence, whatever is shown instead of it. Highlights need that.
const setPlace = (node, at, to) => Object.assign(node, {at, to});

function addText(parent, text, at) {
  for (const piece of text.split(/(--)/).filter(Boolean)) {
    parent.append(setPlace(new Text(piece === "--" ? " – " : piece), at, at + piece.length));
    at += piece.length;
  }
}

// Every word becomes a <span class="w">, and old words are replaced if the reader wants that.
function addWords(parent, text, replacements, at) {
  let position = 0, article = null;
  for (const match of text.matchAll(WORD)) {
    addText(parent, text.slice(position, match.index), at + position);
    position = match.index + match[0].length;
    const [, base, ending] = match[0].match(/^(.*?)(’s)?$/u);
    const modern = replacements[base.toLowerCase()];
    const span = make("span", modern ? capitalLike(modern, base) + (ending || "") : match[0], {className: "w"});
    setPlace(span.firstChild, at + match.index, at + position);
    if (modern) {
      span.classList.add("new");
      span.dataset.old = base;
      span.tabIndex = 0;
      if (article) article.firstChild.data = capitalLike(VOWEL_SOUND.test(modern) ? "an" : "a", article.textContent);
    }
    article = /^an?$/i.test(match[0]) ? span : null;
    parent.append(span);
  }
  addText(parent, text.slice(position), at + position);
}

// What the book has called this person so far: "names" for the full name, "usual" for the short one.
const nameAt = (id, number, kind) => people[id][kind].findLast(([first]) => first <= number)?.[1] ?? "";

const whoAt = (mark, number) => mark.dataset.words ?? nameAt(mark.dataset.id, number, "names");

function textNodes(parent) {
  const walker = document.createTreeWalker(parent, NodeFilter.SHOW_TEXT), nodes = [];
  while (walker.nextNode()) if (walker.currentNode.at !== undefined) nodes.push(walker.currentNode);
  return nodes;
}

function addSentence(parent, sentence, marks, replacements, number) {
  let position = 0;
  for (const [, start, end, id, kind] of marks) {
    addWords(parent, sentence.slice(position, start), replacements, position);
    const span = make("span", "", {className: "who", tabIndex: 0});
    span.dataset[kind === "unnamed" ? "words" : "id"] = id;  // somebody without a name: "my father"
    const other = settings.names === "same" && kind === "name" && nameAt(id, number, "usual");
    addWords(span, other || sentence.slice(start, end), {}, start);
    if (other) for (const node of textNodes(span)) setPlace(node, start, end);  // it stands for the whole name
    parent.append(span);
    position = end;
  }
  addWords(parent, sentence.slice(position), replacements, position);
}

// “No!” becomes “No!”, John said. If the text goes on after the speech, the name stands in front.
// There is no name if the book itself leads to the speech: He thought, “No!”
function addSpeaker(sentences, name) {
  const begins = number => /^[“"—]/.test(sentences[number] ?? "");
  const index = sentences.findIndex(s => s.includes("”"));
  const before = begins(0) ? {before: `${name}: `} : {};
  if (index < 0) return before;
  const sentence = sentences[index], end = sentence.indexOf("”") + 1, rest = sentence.slice(end).trim();
  if (rest && !rest.startsWith("“")) return before;
  if (!begins(sentences.findLastIndex((s, i) => i <= index && s.includes("“")))) return {};
  return {index, end, text: `${sentence[end - 2] === "," ? "" : ","} ${name} said.`};
}

const shownVersion = () => settings.short ? "short" : "original";

function render(paragraph, number) {
  const version = shownVersion(), sentences = paragraph[version];
  const box = make("div", "", {className: "paragraph"});
  box.dataset.number = number;
  const speaker = settings.speakers && paragraph.speaker ? addSpeaker(sentences, nameAt(paragraph.speaker, number, "usual")) : {};
  let line, count = 0;
  sentences.forEach((sentence, index) => {
    // "alas! too evident" is one sentence, but the computer that prepared the book has cut it at the "!"
    const goesOn = /^[“‘(]?\p{Ll}/u.test(sentence);
    if (index === 0 || (settings.breaks && count >= 4 && !goesOn)) {
      box.append(line = make("p"));
      count = 0;
    }
    count++;
    if (index === 0 && speaker.before) line.append(make("span", speaker.before, {className: "added"}));
    const marks = settings.names === "written" ? [] : paragraph.marks[version].filter(m => m[0] === index);
    const span = make("span", "", {className: "sentence", index}), words = settings.modern ? paragraph.words : {};
    if (speaker.index === index) {
      addSentence(span, sentence.slice(0, speaker.end), marks.filter(m => m[2] <= speaker.end), words, number);
      span.append(make("span", speaker.text, {className: "added"}));
      addWords(span, sentence.slice(speaker.end), words, speaker.end);
    } else addSentence(span, sentence, marks, words, number);
    line.append(span, " ");
  });
  paintHighlights(box, paragraph);
  return box;
}

function makeSummary(chapter) {
  const box = make("div"), button = make("button", "Summary (tells you what happens in this chapter)");
  button.onclick = () => { button.replaceWith(make("p", chapter.summary, {className: "summary"})); showPlace(); };
  box.append(button, make("p"));
  return box;
}

function renderPart(part) {
  const chapter = book.chapters[part.chapter], section = make("section");
  section.append(...part.paragraphs.map((p, i) => render(p, part.first + i)));
  if (chapter.parts[0][0] === part.first) {
    const title = make("h1", chapter.title);
    if (chapter.name) section.firstChild.classList.add("chapter-name");
    if (chapter.summary) chapter.name ? section.firstChild.after(makeSummary(chapter)) : section.prepend(makeSummary(chapter));
    section.prepend(title);
  }
  return section;
}

const showText = () => page.replaceChildren(...shown.map(renderPart));

// ---------- Pages and position ----------

const isPaged = () => settings.layout === "pages";
const pageWidth = () => page.getBoundingClientRect().width + 40;  // 40 is the column gap
const pageCount = () => Math.max(1, Math.round((page.scrollWidth + 40) / pageWidth()));
const pageNumber = () => Math.round(page.scrollLeft / pageWidth());

function goToPage(number) {
  page.scrollLeft = number * pageWidth();
  current = findCurrent();
  showPlace();
}

function findCurrent() {
  const view = page.getBoundingClientRect(), boxes = [...page.querySelectorAll(".paragraph")];
  const visible = boxes.filter(box => [...box.getClientRects()].some(r =>
    r.right > view.left + 1 && r.left < view.right - 1 && r.bottom > view.top + 1 && r.top < view.bottom - 1));
  const starting = visible.find(box => { const r = box.getClientRects()[0]; return r.left >= view.left - 1 && r.top >= view.top - 1; });
  return Number((starting || visible[0] || boxes[0]).dataset.number);
}

const partOf = number => shown.find(p => number < p.first + p.paragraphs.length);

function showPlace() {
  localStorage.setItem(`position:${bookId}`, current);
  if (part !== partOf(current)) { part = partOf(current); showPart(); }
  const percent = Math.round(current / (parts.at(-1)[1] + 1) * 100);
  $("#progress").textContent = `${percent}% read`;
  $(".progress span").style.width = `${percent}%`;
  $("#page").textContent = isPaged() ? `Page ${pageNumber() + 1} of ${pageCount()}` : "";
  for (const box of page.querySelectorAll(".paragraph")) box.classList.toggle("current", Number(box.dataset.number) === current);
  showSaved();
}

// Marks the reader's part in the table of contents and above the text.
function showPart() {
  const chapter = book.chapters[part.chapter], inChapter = chapter.parts.findIndex(([first]) => first === part.first);
  $("#place").textContent = chapter.title + (chapter.parts.length > 1 ? ` · part ${inChapter + 1} of ${chapter.parts.length}` : "");
  $("#chapter-list .current")?.classList.remove("current");
  $("#chapter-list [aria-current]")?.removeAttribute("aria-current");
  const item = $("#chapter-list").children[part.chapter];
  item.classList.add("current");
  (item.querySelectorAll(".parts button")[inChapter] || item.firstChild).setAttribute("aria-current", "true");
  item.scrollIntoView({block: "nearest"});
}

function goToParagraph(number) {
  const box = page.querySelector(`[data-number="${number}"]`), view = page.getBoundingClientRect();
  const target = number === partOf(number).first ? box.parentElement : box;  // so that the chapter title is visible
  const place = target.getClientRects()[0];
  if (isPaged()) page.scrollLeft = Math.floor((place.left - view.left + page.scrollLeft + 1) / pageWidth()) * pageWidth();
  else page.scrollTop += place.top - view.top;
  current = number;
  showPlace();
}

const loadPart = async number => ({number, ...await getJson(`/api/books/${bookId}/parts/${number}`)});

// When scrolling, the parts before and after are added before the reader gets there.
async function addParts() {
  while (!isPaged()) {
    const list = shown, view = page.clientHeight, before = shown[0].number - 1, after = shown.at(-1).number + 1;
    const isAfter = parts[after] && page.scrollHeight - page.scrollTop - view < 2 * view;
    if (!isAfter && !(parts[before] && page.scrollTop < view)) return;
    const added = await loadPart(isAfter ? after : before);
    if (shown !== list) continue;  // another chapter was opened in the meantime
    if (isAfter) { shown.push(added); page.append(renderPart(added)); continue; }
    const height = page.scrollHeight;
    shown.unshift(added);
    page.prepend(renderPart(added));
    page.scrollTop += page.scrollHeight - height;
  }
}
let adding;
const fillPage = () => adding ??= addParts().finally(() => { adding = null; });

async function openPart(number, paragraph) {
  const opened = await loadPart(number);
  shown = [opened];
  showText();
  goToParagraph(paragraph ?? opened.first);
  await fillPage();
  if (!isPaged()) goToParagraph(paragraph ?? opened.first);  // near the end of a part there was no text below it before
}

async function turn(step) {
  hideBubble();
  if (!isPaged()) return page.scrollBy({top: step * page.clientHeight * 0.85});
  stopListening();
  if (pageNumber() + step >= 0 && pageNumber() + step < pageCount()) return goToPage(pageNumber() + step);
  if (!parts[part.number + step]) return;
  await openPart(part.number + step);
  if (step < 0) goToPage(pageCount() - 1);
}

// ---------- Settings ----------

function applyLook() {
  const root = document.documentElement;
  Object.assign(root.dataset, {theme: settings.theme, layout: settings.layout, focus: settings.focus, quiet: settings.quiet});
  for (const name of ["size", "letters", "words", "width"]) root.style.setProperty(`--${name}`, settings[name]);
  root.style.setProperty("--line-height", settings.line);
  root.style.setProperty("--font", `"${settings.font}"`);
  page.style.columnWidth = "";
  page.style.columnWidth = isPaged() ? `${page.clientWidth}px` : "auto";
}

function showSettings() {
  const preset = Object.keys(PRESETS).find(name => Object.entries(PRESETS[name]).every(([key, value]) => settings[key] === value));
  $("#presets").replaceChildren(...Object.keys(PRESETS).map(name => {
    const button = make("button", name, {onclick: () => change(PRESETS[name])});
    button.setAttribute("aria-pressed", name === preset);
    return button;
  }));
  for (const input of $("#settings").querySelectorAll("[name]")) {
    if (input.type === "range") input.value = settings[input.name];
    else input.checked = input.type === "radio" ? input.value === settings[input.name] : settings[input.name];
  }
}

function change(values) {
  const place = current;
  Object.assign(settings, values);
  localStorage.setItem("reader-settings", JSON.stringify(settings));
  if ("speed" in values || "voice" in values) { audio.playbackRate = settings.speed; return; }
  applyLook();
  if ("layout" in values || Object.keys(values).some(name => name in PRESETS.Original)) {
    stopListening();
    showSettings();
    if (isPaged()) shown = [partOf(place)];
    showText();
    showNotes();
  }
  goToParagraph(place);
  fillPage().then(() => { if (current !== place) goToParagraph(place); });
  if ("font" in values)  // the pages change once the new font has loaded
    document.fonts.load(`20px "${settings.font}"`).then(() => { applyLook(); goToParagraph(place); });
}

$("#settings").addEventListener("input", ({target}) => {
  const isNumber = target.type === "range";
  change({[target.name]: target.type === "checkbox" ? target.checked : isNumber ? Number(target.value) : target.value});
});

// ---------- Bubble ----------

const numberOf = target => Number(target.closest(".paragraph").dataset.number);

function showBubble(target) {
  const notes = marksAround(target).map(h => h.note).filter(Boolean);
  const hint = target.closest(".new") ? `Original word: ${target.closest(".new").dataset.old}`
    : target.closest(".who") ? whoAt(target.closest(".who"), numberOf(target)) : "";
  const lines = [...notes.map(note => make("p", note, {className: "own"})), ...(hint ? [make("p", hint)] : [])];
  if (!lines.length) return hideBubble();
  const isSame = !bubble.hidden && notes.length && lines.map(p => p.textContent).join() === [...bubble.children].map(p => p.textContent).join();
  if (isSame) return;  // so that a note doesn't jump from word to word
  bubble.replaceChildren(...lines);
  bubble.hidden = false;
  const place = target.getClientRects()[0], size = bubble.getBoundingClientRect();
  bubble.style.left = `${Math.max(8, Math.min(place.left, innerWidth - size.width - 8))}px`;
  bubble.style.top = `${place.top > size.height + 12 ? place.top - size.height - 8 : place.bottom + 8}px`;
}
const hideBubble = () => { bubble.hidden = true; };

for (const event of ["pointerover", "focusin"]) page.addEventListener(event, e => showBubble(e.target));
page.addEventListener("pointerleave", hideBubble);
page.addEventListener("focusout", hideBubble);

// ---------- Explanations ----------

const speechUrl = text => `/api/speak?${new URLSearchParams({text: text.trim(), voice: settings.voice})}`;
const say = text => { stopListening(); audio.src = speechUrl(text); play(); };

// The popup opens below the word, or above it if there is more room.
function placePopup(place) {
  const popup = $("#popup"), below = innerHeight - place.bottom > innerHeight / 2;
  popup.style.left = `${Math.max(12, Math.min(place.left, innerWidth - popup.offsetWidth - 12))}px`;
  popup.style.top = below ? `${place.bottom + 10}px` : "auto";
  const highest = innerHeight * 0.52 - 12;  // the popup can take up 48% of the height
  popup.style.bottom = below ? "auto" : `${Math.max(12, Math.min(innerHeight - place.top + 10, highest))}px`;
}
const isWriting = () => { const box = $("#popup textarea"); return box && box.value !== box.defaultValue; };
$("#popup").onclick = e => { if (e.target === $("#popup") && !isWriting()) $("#popup").close(); };  // a click next to it

const isWord = text => /^[\p{L}’-]+$/u.test(text);
const isPerson = text => /^(he|him|his|she|hers?|himself|herself)$/i.test(text);

async function explain({text, number, person, words, isSelection, place, highlight}) {
  const body = make("div"), add = (tag, content, props) => { const e = make(tag, content, props); body.append(e); return e; };
  $("#popup-title").textContent = person ? nameAt(person.id, number, "usual") : text;
  $("#popup-body").replaceChildren(body);
  $("#popup").showModal();
  if (highlight) {
    const own = make("div", "", {className: "own-note"});
    own.dataset.color = highlight.color;
    if (highlight.note) own.append(make("p", highlight.note));
    own.append(make("button", highlight.note ? "Change note or colour" : "Add a note or change colour",
                    {onclick: () => editHighlight(highlight, place)}));
    body.append(own);
  }
  placePopup(place);

  if (!person && isPerson(text)) add("p", words ? `Here: ${words}.` : "It is not certain who is meant here.");
  else if (!person && isWord(text)) await addDictionary(add, text, number);
  if (person || (isSelection && app.ai)) await addStory(add, person?.id || text, number);
  else if (app.ai) add("button", "Who or what is this?", {onclick: e => { e.target.remove(); addStory(add, text, number); }});
}

async function addDictionary(add, text, number) {
  const words = paragraphAt(number).words, base = text.toLowerCase().replace(/’s$/, "");
  const {word, sound, meanings} = await getJson(`/api/define?${new URLSearchParams({word: base})}`);
  if (sound) add("p", `${word}, said as /${sound}/`);
  if (words[base]) add("p", `Here it means: ${words[base]}`);
  for (const [kind, meaning] of meanings) add("p", `${meaning} (${kind})`);
  if (!meanings.length && !words[base]) add("p", "This word is not in the dictionary.");
  add("button", "Hear the word", {onclick: () => say(text)});
  const meaning = words[base] || meanings[0]?.[1];
  if (meaning) add("button", "Hear the meaning", {onclick: () => say(meaning)});
}

async function addStory(add, name, number) {
  const answer = add("p", "Looking back through the story…");
  try {
    const found = await getJson(`/api/books/${bookId}/who?${new URLSearchParams({name, paragraph: number})}`);
    answer.textContent = found.answer;
    if (found.first_seen !== null)
      add("p", `First named in ${chapterOf(found.first_seen)}.`);
    add("p", "Written by AI from the story so far. It can be wrong.", {className: "note"});
  } catch (error) { answer.textContent = error.message; }
}

function explainWord(target) {
  const word = target.closest(".w"), marked = target.closest(".who");
  const highlight = marksAround(target)[0];
  if (!word && !marked && !highlight) return;
  hideBubble();
  if (!word && !marked) return editHighlight(highlight, target.getClientRects()[0]);
  const number = numberOf(target);
  explain({text: target.closest(".new")?.dataset.old || word?.textContent, number, person: marked && people[marked.dataset.id], words: marked?.dataset.words,
           place: (marked || word).getClientRects()[0], highlight});
}

page.addEventListener("click", e => { if (getSelection().isCollapsed && e.target.closest(".paragraph")) explainWord(e.target); });

// ---------- Highlights and notes ----------

// A highlight is {id, version, start, end, color, note, text, source}. Start and end are [paragraph, sentence, character]
// in the book's own text. "text" is what the reader saw, "source" is the book's text, one line per paragraph.
const COLORS = ["green", "blue", "pink", "purple"];
const notesKey = `notes:${bookId}`;
const readHighlights = () => JSON.parse(localStorage.getItem(notesKey) || "[]");
let highlights = readHighlights();
let lastColor = COLORS[0], filter = "all";

const compare = (a, b) => a[0] - b[0] || a[1] - b[1] || (a[2] ?? 0) - (b[2] ?? 0);
const paragraphAt = number => partOf(number).paragraphs[number - partOf(number).first];
const isShown = highlight => ["both", shownVersion()].includes(highlight.version);
const marksAround = target => {  // the innermost first
  const found = [];
  for (let mark = target.closest(".mark"); mark; mark = mark.parentElement.closest(".mark"))
    found.push(highlights.find(h => h.id === Number(mark.dataset.id)));
  return found;
};

// Which characters of a sentence are highlighted.
function rangeIn({start, end}, number, index) {
  const limit = place => { const order = compare([number, index], place.slice(0, 2)); return order < 0 ? Infinity : order ? 0 : place[2]; };
  return [limit(start), limit(end)];
}
const sourceOf = (highlight, sentences, number) =>
  sentences.map((sentence, index) => sentence.slice(...rangeIn(highlight, number, index))).filter(Boolean).join(" ");

// Words, dashes and replaced names are highlighted as a whole.
const isWhole = node => node.parentElement.closest(".w") || node.length !== node.to - node.at;

function cut(node, at) {
  const rest = setPlace(node.splitText(at - node.at), at, node.to);
  node.to = at;
  return rest;
}

function paint(box, highlight) {
  const number = Number(box.dataset.number), marks = [];
  const wrap = node => {
    const mark = make("mark", "", {className: "mark"});
    Object.assign(mark.dataset, {id: highlight.id, color: highlight.color});
    node.replaceWith(mark);
    mark.append(node);
    marks.push(mark);
  };
  for (const sentence of box.querySelectorAll(".sentence")) {
    const [from, to] = rangeIn(highlight, number, sentence.index);
    for (let node of textNodes(sentence)) {
      if (node.to <= from || node.at >= to) continue;
      if (!isWhole(node)) {
        if (node.at < from) node = cut(node, from);
        if (node.to > to) cut(node, to);
      }
      wrap(node.parentElement.closest(".w") || node);
    }
    if (from < Infinity && to === Infinity) wrap(sentence.nextSibling);  // the space before the next sentence
  }
  if (number === highlight.start[0] && marks.length) marks[0].tabIndex = 0;
  if (number === highlight.end[0] && highlight.note) marks.at(-1)?.classList.add("noted");
}

function paintHighlights(box, paragraph) {
  const number = Number(box.dataset.number);
  for (const highlight of highlights) {
    if (number < highlight.start[0] || number > highlight.end[0] || !isShown(highlight)) continue;
    // If the book was prepared again, the text can be different. Then only the list shows the highlight.
    const isUnchanged = sourceOf(highlight, paragraph[shownVersion()], number) === highlight.source[number - highlight.start[0]];
    if (isUnchanged) paint(box, highlight);
  }
}

function showHighlights() {
  for (const mark of page.querySelectorAll(".mark")) mark.replaceWith(...mark.childNodes);
  for (const box of page.querySelectorAll(".paragraph")) paintHighlights(box, paragraphAt(Number(box.dataset.number)));
  showNotes();
}

function storeHighlights(changed) {
  highlights = changed.sort((a, b) => compare(a.start, b.start) || compare(b.end, a.end));  // a longer one lies below
  localStorage.setItem(notesKey, JSON.stringify(highlights));
  showHighlights();
}
function saveHighlight(highlight) {
  lastColor = highlight.color;
  storeHighlights([...readHighlights().filter(h => h.id !== highlight.id), highlight]);
}
const removeHighlight = id => storeHighlights(readHighlights().filter(h => h.id !== id));
addEventListener("storage", e => { if (e.key === notesKey && part) { highlights = readHighlights(); showHighlights(); } });  // another tab

const makeColors = (chosen, choose) => COLORS.map(color => {
  const button = make("button", "", {type: "button", className: "color", title: color, onclick: () => choose(color)});
  button.dataset.color = color;
  button.setAttribute("aria-label", color);
  if (chosen !== undefined) button.setAttribute("aria-pressed", color === chosen);
  return button;
});

function makeRemoveButton(highlight, done = () => {}) {
  const button = make("button", "Remove", {type: "button", className: "quiet"});
  button.onclick = () => {
    if (highlight.note && button.textContent === "Remove") { button.textContent = "Remove the note too?"; return; }
    removeHighlight(highlight.id);
    done();
  };
  return button;
}

function editHighlight(highlight, place) {
  const isNew = !highlights.some(h => h.id === highlight.id), popup = $("#popup");
  const form = make("form", "", {className: "edit"}), colors = make("div", "", {className: "colors"}), buttons = make("div");
  const text = make("textarea", highlight.note, {rows: 4, maxLength: 2000, placeholder: "Write a note…"});
  text.setAttribute("aria-label", "Your note");
  let color = highlight.color;
  const choose = chosen => { color = chosen; colors.replaceChildren(...makeColors(color, choose)); };
  choose(color);
  buttons.append(make("button", "Save", {className: "primary"}));
  if (!isNew) buttons.append(makeRemoveButton(highlight, () => popup.close()));
  form.append(text, colors, buttons);
  form.onsubmit = event => {
    event.preventDefault();
    popup.close();
    saveHighlight({...highlight, color, note: text.value.trim()});
  };
  $("#popup-title").textContent = "Your note";
  $("#popup-body").replaceChildren(form);
  if (!popup.open) popup.showModal();
  placePopup(place);
  text.focus();
}

// Where the selected text is in the book, or null if nothing in the book is selected.
function findSelection() {
  const selection = getSelection();
  if (selection.isCollapsed || !selection.rangeCount) return null;
  const range = selection.getRangeAt(0), pieces = [];
  for (const box of page.querySelectorAll(".paragraph")) {
    if (!range.intersectsNode(box)) continue;
    for (const node of textNodes(box)) {
      if (!range.intersectsNode(node)) continue;
      const from = node === range.startContainer ? range.startOffset : 0;
      const to = node === range.endContainer ? range.endOffset : node.length;
      if (from === to) continue;
      const place = [Number(box.dataset.number), node.parentElement.closest(".sentence").index], who = node.parentElement.closest(".who");
      pieces.push(isWhole(node) ? {place, who, at: node.at, to: node.to, text: node.data}
        : {place, who, at: node.at + from, to: node.at + to, text: node.data.slice(from, to)});
    }
  }
  while (pieces.length && !pieces[0].text.trim()) pieces.shift();
  while (pieces.length && !pieces.at(-1).text.trim()) pieces.pop();
  if (!pieces.length) return null;
  const first = pieces[0], last = pieces.at(-1);
  const start = [...first.place, first.at + first.text.length - first.text.trimStart().length];
  const end = [...last.place, last.to - last.text.length + last.text.trimEnd().length];
  const text = pieces.map(({place, text}, i) => {
    const before = pieces[i - 1]?.place ?? place;
    return (place[0] !== before[0] ? "\n" : place[1] !== before[1] ? " " : "") + text;
  }).join("").trim();
  const who = first.who?.textContent === text ? first.who.dataset : {};  // the same as a click on the name
  return {start, end, text, person: people[who.id], words: who.words, number: start[0], isSelection: true, place: range.getBoundingClientRect()};
}

function makeHighlight({start, end, text}) {
  const paragraphs = [];
  for (let number = start[0]; number <= end[0]; number++) paragraphs.push(paragraphAt(number));
  const isSame = paragraphs.every(p => p.short.join("\n") === p.original.join("\n"));
  const version = isSame ? "both" : shownVersion();
  const existing = highlights.find(h => h.version === version && !compare(h.start, start) && !compare(h.end, end));
  return existing ?? {id: Date.now(), version, start, end, color: lastColor, note: "", text,
    source: paragraphs.map((p, i) => sourceOf({start, end}, p[shownVersion()], start[0] + i))};
}

let selected = null, isDragging = false;
function showSelection() {
  const bar = $("#selection");
  selected = isDragging || $("#popup").open ? null : findSelection();
  bar.hidden = !selected;
  if (!selected) return;
  $("#ask").hidden = selected.text.length > 200 || !(app.ai || selected.person || isWord(selected.text));
  bar.style.left = `${Math.max(12, Math.min(selected.place.left, innerWidth - bar.offsetWidth - 12))}px`;
  bar.style.top = `${Math.max(12, Math.min(selected.place.bottom + 10, innerHeight - bar.offsetHeight - 12))}px`;
}
document.addEventListener("selectionchange", showSelection);
page.addEventListener("pointerdown", e => { isDragging = e.pointerType === "mouse"; });
for (const event of ["pointerup", "pointercancel"]) addEventListener(event, () => { isDragging = false; showSelection(); });

$("#selection").onmousedown = event => event.preventDefault();  // so that the text stays selected
$("#selection").prepend(...makeColors(undefined, color => {
  saveHighlight({...makeHighlight(selected), color});
  getSelection().removeAllRanges();
}));
$("#add-note").onclick = () => {
  const {place} = selected, highlight = makeHighlight(selected);
  getSelection().removeAllRanges();
  editHighlight(highlight, place);
};
$("#ask").onclick = () => explain(selected);

function showNotes() {
  const choose = name => { filter = name; showNotes(); };
  const makeFilter = (name, text) => {
    const button = make("button", text, {onclick: () => choose(name)});
    button.setAttribute("aria-pressed", filter === name);
    return button;
  };
  const colors = make("div", "", {className: "colors"});
  colors.append(...makeColors(filter, choose));
  $("#note-filter").replaceChildren(makeFilter("all", "All"), makeFilter("notes", "With note"), colors);
  $("#note-filter").hidden = $("#download-notes").hidden = !highlights.length;

  const found = highlights.filter(h => filter === "all" || (filter === "notes" ? h.note : h.color === filter));
  const list = $("#note-list");
  list.replaceChildren();
  if (!found.length) list.append(make("p", highlights.length ? "Nothing here yet." : "Select text in the book to highlight it or to write a note.", {className: "muted"}));
  let chapter;
  for (const highlight of found) {
    const [number] = highlight.start, card = make("article"), buttons = make("div");
    if (chapter !== chapterOf(number)) list.append(make("h3", chapter = chapterOf(number)));
    card.dataset.color = highlight.color;
    const quote = make("button", "", {className: "quote", title: "Show it in the book", onclick: () => showQuote(number, highlight.id)});
    quote.append(make("span", highlight.text));
    card.append(quote);
    if (highlight.note) card.append(make("p", highlight.note));
    if (!isShown(highlight)) card.append(make("small", highlight.version === "short"
      ? "Marked while “Short sentences” was on. Turn it on to see the mark."
      : "Marked while “Short sentences” was off. Turn it off to see the mark."));
    const edit = make("button", highlight.note ? "Edit" : "Add note", {className: "quiet"});
    edit.onclick = () => editHighlight(highlight, edit.getBoundingClientRect());
    buttons.append(edit, makeRemoveButton(highlight));
    card.append(buttons);
    list.append(card);
  }
}

$("#download-notes").onclick = () => {
  const lines = [book.title, book.author];
  let chapter;
  for (const {start, text, note} of highlights) {
    if (chapter !== chapterOf(start[0])) lines.push("", "", chapter = chapterOf(start[0]));
    lines.push("", text);
    if (note) lines.push(`Note: ${note}`);
  }
  const url = URL.createObjectURL(new Blob([lines.join("\n") + "\n"], {type: "text/plain"}));
  make("a", "", {href: url, download: `${book.title.replace(/[\\/:*?"<>|]/g, "")} - notes.txt`}).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

// ---------- Questions ----------

// The last paragraph that ends on the page. The rest of a longer one has not been read yet.
function lastRead() {
  const view = page.getBoundingClientRect();
  const ended = [...page.querySelectorAll(".paragraph")].filter(box => {
    const end = [...box.getClientRects()].at(-1);
    return end.right <= view.right + 1 && end.bottom <= view.bottom + 1;
  });
  return Number(ended.at(-1)?.dataset.number ?? Math.max(0, current - 1));
}

let returnTo = null;  // before looking at a quote: the reader's place, and the last paragraph read
async function goTo(number) {
  stopListening();
  const inText = number >= shown[0].first && number <= parts[shown.at(-1).number][1];
  if (inText) goToParagraph(number);
  else await openPart(parts.findIndex(([first, last]) => first <= number && number <= last), number);
}

async function showQuote(number, highlightId) {
  returnTo ??= {place: current, read: lastRead()};
  $("#return").hidden = false;
  if (isNarrow()) for (const name of ["questions", "notes"]) openPanel(name, false);
  await goTo(number);
  const marks = [...page.querySelectorAll(`.mark[data-id="${highlightId}"]`)];
  if (marks.length && !isVisible(marks[0])) bringIntoView(marks[0]);
  const found = marks.length ? marks : [page.querySelector(`[data-number="${number}"]`)];
  for (const element of found) element.classList.add("found");
  setTimeout(() => { for (const element of found) element.classList.remove("found"); }, marks.length ? 1200 : 3000);
}
$("#return").onclick = async () => { $("#return").hidden = true; await goTo(returnTo.place); returnTo = null; };

const chapterOf = number => book.chapters.find(c => c.parts.at(-1)[1] >= number).title;

async function askBook(question, paragraph, note = "") {
  const box = make("article"), title = make("h3", question), waiting = make("p", "Searching what you have read…", {className: "muted"});
  if (note) title.append(make("small", note));
  box.append(title, waiting);
  $("#answers").prepend(box);
  let reply = {detail: "This question can't be answered right now. Please ask again."};
  try {
    const response = await fetch(`/api/books/${bookId}/ask`, {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question, paragraph})});
    if (response.ok || response.status === 503) reply = await response.json();  // 503 says what is wrong, such as a missing Ollama
  } catch { /* the message above is shown */ }
  waiting.remove();
  if (!reply.answer) return box.append(make("p", reply.detail));
  box.append(make("p", reply.answer));
  for (const {paragraph, text} of reply.quotes) {
    const quote = make("button", `“${text}”`, {className: "quote", onclick: () => showQuote(paragraph)});
    quote.append(make("small", `Show it in ${chapterOf(paragraph)}`));
    box.append(quote);
  }
  box.append(make("p", "Written by AI from what you have read so far. It can be wrong.", {className: "note"}));
  if (!app.ai) box.scrollIntoView({block: "start"});  // it could be below a long list of questions
}

let isAsking = false;
async function askOne(...asked) {  // one question at a time
  if (isAsking) return;
  isAsking = true;
  for (const button of $("#questions").querySelectorAll("form button, #saved button")) button.disabled = true;
  await askBook(...asked);
  for (const button of $("#questions").querySelectorAll("form button, #saved button")) button.disabled = false;
  isAsking = false;
}

$("#question-form").onsubmit = event => {
  event.preventDefault();
  const question = $("#question").value.trim();
  if (!question || isAsking) return;
  $("#question").value = "";
  askOne(question, returnTo?.read ?? lastRead());
};

// Without AI: questions that were answered beforehand. A later one could give something away, so the server leaves it out.
function makeSaved({question, paragraph}) {
  const button = make("button", question, {disabled: isAsking, onclick: () => askOne(question, paragraph, `Answered for ${chapterOf(paragraph)}`)});
  if (app.demo) button.append(make("small", `Tells the story up to ${chapterOf(paragraph)}`));
  return button;
}

function makeEarlier(questions) {
  const box = make("details", "", {open: !!$("#saved details")?.open});
  box.append(make("summary", "Earlier questions"));
  let chapter;
  for (const saved of questions) {
    if (chapter !== chapterOf(saved.paragraph)) box.append(make("h3", chapter = chapterOf(saved.paragraph)));
    box.append(makeSaved(saved));
  }
  return box;
}

let savedUntil;  // the last paragraph read for which the questions were asked from the server
async function showSaved() {
  if (app.ai || $("#questions").hidden) return;
  const read = returnTo?.read ?? lastRead();
  if (read === savedUntil) return;
  savedUntil = read;
  const {questions, next} = await getJson(`/api/books/${bookId}/questions?read=${read}`);
  if (read !== savedUntil) return;  // the reader has moved on, and a newer reply follows
  const list = $("#saved-list"), key = JSON.stringify([questions, next]);
  if (list.dataset.key === key) return;  // new buttons would take the focus away
  list.dataset.key = key;
  const first = app.demo ? questions : questions.slice(0, 3), earlier = questions.slice(first.length);
  list.replaceChildren(...first.map(makeSaved));
  if (earlier.length) list.append(makeEarlier(earlier));
  if (!questions.length) list.append(make("p", next === null ? "This book has no questions." : `The first question appears in ${chapterOf(next)}.`));
}

function adaptToMode() {
  $("#question-form").hidden = !app.ai;
  $("#saved").hidden = app.ai;
  if (app.ai) return;
  $("#ask").textContent = "Look up";
  if (app.demo) $("#saved-about").textContent = "These questions were answered beforehand. New ones need the full version, which runs on your own computer.";
  else $("#notes-place").textContent = "Saved on this computer. Updates keep them.";
}

$("#question").addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); $("#question-form").requestSubmit(); }
});

// ---------- Listening ----------

const audio = new Audio();
let reading = null;  // the sentence that is being read aloud

const play = () => { audio.playbackRate = settings.speed; return audio.play().catch(e => { if (e.name !== "AbortError") stopListening(); }); };
const isVisible = span => { const r = span.getClientRects()[0], v = page.getBoundingClientRect();
  return r.left >= v.left - 1 && r.right <= v.right + 1 && r.top >= v.top - 1 && r.bottom <= v.bottom + 1; };

function bringIntoView(span) {
  if (isPaged()) goToPage(Math.floor((span.getClientRects()[0].left - page.getBoundingClientRect().left + page.scrollLeft + 1) / pageWidth()));
  else span.scrollIntoView({block: "center"});
}

function showListen(text) {
  $("#listen span").textContent = text;
  $("#listen").setAttribute("aria-label", text);
  $("#listen use").setAttribute("href", text === "Pause" ? "#i-pause" : "#i-play");
}

function stopListening() {
  audio.pause();
  reading?.classList.remove("reading");
  reading = null;
  showListen("Listen");
}

async function read(sentence) {
  if (!sentence) {  // the part has ended
    const next = shown.at(-1).number + 1;
    if (!parts[next]) return stopListening();
    await openPart(next);
    sentence = page.querySelector(".sentence");
  }
  if (!reading) showListen("Loading…");
  reading?.classList.remove("reading");
  reading = sentence;
  sentence.classList.add("reading");
  if (!isVisible(sentence)) bringIntoView(sentence);
  audio.src = speechUrl(sentence.textContent);
  await play();
  const next = nextSentence(sentence);
  if (next) fetch(speechUrl(next.textContent));  // so that there is no gap
}

function nextSentence(sentence) {
  const all = [...page.querySelectorAll(".sentence")];
  return all[all.indexOf(sentence) + 1];
}

function listen() {
  if (!reading) return read([...page.querySelectorAll(".sentence")].find(isVisible) || page.querySelector(".sentence"));
  audio.paused ? play() : audio.pause();
}

audio.onplaying = () => { if (reading) showListen("Pause"); };
audio.onpause = () => { if (!audio.ended) showListen("Listen"); };
audio.onended = () => { if (reading) read(nextSentence(reading)); };
$("#listen").onclick = listen;
$("#try-voice").onclick = () => say("Hello! This is how I read a book to you.");

// ---------- Buttons, keys and swipes ----------

$("#next").onclick = () => turn(1);
$("#back").onclick = () => turn(-1);

// On small screens the panels lie over the text, one at a time. All but the sidebar share a place.
const PANELS = ["sidebar", "settings", "questions", "notes"];
const isNarrow = () => innerWidth <= 900;
function openPanel(name, open) {
  if (open) for (const other of PANELS)
    if (other !== name && !$(`#${other}`).hidden && (isNarrow() || (name !== "sidebar" && other !== "sidebar"))) openPanel(other, false);
  $(`#${name}`).hidden = !open;
  $(`#toggle-${name}`).setAttribute("aria-expanded", open);
  document.documentElement.dataset[name] = open ? "open" : "closed";
  if (part) { const place = current; applyLook(); goToParagraph(place); }
}
for (const name of PANELS) $(`#toggle-${name}`).onclick = () => {
  openPanel(name, $(`#${name}`).hidden);
  if (name === "questions" && !$("#questions").hidden) app.ai ? $("#question").focus() : showSaved();
  if (!isNarrow()) localStorage.setItem("sidebar", document.documentElement.dataset.sidebar);
};
for (const name of PANELS.slice(1)) $(`#close-${name}`).onclick = () => { openPanel(name, false); $(`#toggle-${name}`).focus(); };
$("#reading").addEventListener("click", event => {  // a tap next to the open panel only closes it
  if (!isNarrow() || event.target.closest("header") || PANELS.every(name => $(`#${name}`).hidden)) return;
  event.stopPropagation();
  for (const name of PANELS) openPanel(name, false);
}, true);

document.addEventListener("keydown", event => {
  if ($("#popup").open || event.ctrlKey || event.altKey || event.metaKey) return;
  if (event.key === "Escape") { hideBubble(); for (const name of PANELS.slice(1)) if (!$(`#${name}`).hidden) $(`#close-${name}`).click(); }
  if (event.target.closest("input, textarea")) return;
  const step = {ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1}[event.key];
  if (step) { event.preventDefault(); turn(step); }
  const lines = {ArrowDown: 1, ArrowUp: -1}[event.key];
  if (lines && !isPaged()) { event.preventDefault(); page.scrollTop += lines * 80; }
  if (event.key === "Enter" && event.target.closest(".who, .new, .mark")) { event.preventDefault(); explainWord(event.target); }
  if (event.key === " " && !event.target.closest("button, a")) { event.preventDefault(); listen(); }
});

let touchStart;
page.addEventListener("touchstart", e => { touchStart = e.changedTouches[0]; }, {passive: true});
page.addEventListener("touchend", e => {
  const x = e.changedTouches[0].clientX - touchStart.clientX, y = e.changedTouches[0].clientY - touchStart.clientY;
  if (isPaged() && Math.abs(x) > 60 && Math.abs(x) > 2 * Math.abs(y) && getSelection().isCollapsed) turn(x < 0 ? 1 : -1);
});
page.addEventListener("pointermove", e => {
  const box = settings.focus && e.target.closest(".paragraph");
  if (box && Number(box.dataset.number) !== current) { current = Number(box.dataset.number); showPlace(); }
});
page.addEventListener("scroll", () => { if (!isPaged() && part) { hideBubble(); showSelection(); current = findCurrent(); showPlace(); fillPage(); } });
addEventListener("resize", () => { const place = current; applyLook(); goToParagraph(place); });

// ---------- Start ----------

function fillChapters() {
  let count = 0;
  const open = number => { if (isNarrow()) openPanel("sidebar", false); stopListening(); openPart(number); };
  $("#chapter-list").replaceChildren(...book.chapters.map(chapter => {
    const first = count, item = make("li"), button = make("button", chapter.title, {onclick: () => open(first)});
    if (chapter.name) button.append(make("small", chapter.name));
    item.append(button);
    if (chapter.parts.length > 1) {
      const row = make("div", "", {className: "parts"});
      row.append(...chapter.parts.map((_, i) => make("button", `Part ${i + 1}`, {onclick: () => open(first + i)})));
      item.append(row);
    }
    count += chapter.parts.length;
    return item;
  }));
}

try {
  app = await getJson("/api/settings");
  book = await getJson(`/api/books/${bookId}`);
  document.title = book.title;
  people = Object.fromEntries(book.characters.map(c => [c.id, c]));
  parts = book.chapters.flatMap(c => c.parts);
  $("#book-title").textContent = book.title;
  $("#book-author").textContent = book.author;
  fillChapters();
  showNotes();
  adaptToMode();
  openPanel("sidebar", !isNarrow() && localStorage.getItem("sidebar") !== "closed");
  showSettings();
  applyLook();
  await document.fonts.load(`20px "${settings.font}"`);
  const saved = Math.min(parts.at(-1)[1], Number(localStorage.getItem(`position:${bookId}`) || 0));
  await openPart(Math.max(0, parts.findIndex(([a, b]) => a <= saved && saved <= b)), saved);
} catch (error) {
  page.textContent = `The book can't be opened. ${error.message}`;
}
