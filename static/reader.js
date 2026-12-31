const $ = selector => document.querySelector(selector);
const make = (tag, text = "", props = {}) => Object.assign(document.createElement(tag), {textContent: text}, props);

const PRESETS = {
  Original: {short: false, modern: false, breaks: false, speakers: false, names: "written"},
  Easier: {short: true, modern: false, breaks: true, speakers: true, names: "hover"},
  Easiest: {short: true, modern: true, breaks: true, speakers: true, names: "same"},
};
const LOOK = {theme: "cream", font: "Lexend", size: 20, line: 1.7, letters: 0, words: 0, width: 65, layout: "scroll",
              focus: false, voice: "af_heart", speed: 1};
const settings = {...PRESETS.Easier, ...LOOK, ...JSON.parse(localStorage.getItem("reader-settings") || "{}")};

const bookId = new URLSearchParams(location.search).get("book");
const page = $("#book"), bubble = $("#bubble");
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

// Every word becomes a <span class="w">, and old words are replaced if the reader wants that.
function addWords(parent, text, replacements) {
  text = text.replaceAll("--", " – ");
  let position = 0, article = null;
  for (const match of text.matchAll(WORD)) {
    parent.append(text.slice(position, match.index));
    position = match.index + match[0].length;
    const [, base, ending] = match[0].match(/^(.*?)(’s)?$/u);
    const modern = replacements[base.toLowerCase()];
    const span = make("span", modern ? capitalLike(modern, base) + (ending || "") : match[0], {className: "w"});
    if (modern) {
      span.classList.add("new");
      span.dataset.old = base;
      span.tabIndex = 0;
      if (article) article.textContent = capitalLike(VOWEL_SOUND.test(modern) ? "an" : "a", article.textContent);
    }
    article = /^an?$/i.test(match[0]) ? span : null;
    parent.append(span);
  }
  parent.append(text.slice(position));
}

// What the book has called this person so far: "names" for the full name, "usual" for the short one.
const nameAt = (id, number, kind) => people[id][kind].findLast(([first]) => first <= number)?.[1] ?? "";

function addSentence(parent, sentence, marks, replacements, number) {
  let position = 0;
  for (const [, start, end, id, kind] of marks) {
    addWords(parent, sentence.slice(position, start), replacements);
    const span = make("span", "", {className: "who", tabIndex: 0});
    span.dataset.id = id;
    const text = settings.names === "same" && kind === "name" && nameAt(id, number, "usual") || sentence.slice(start, end);
    addWords(span, text, {});
    parent.append(span);
    position = end;
  }
  addWords(parent, sentence.slice(position), replacements);
}

// “No!” becomes “No!”, John said. If the text goes on after the speech, the name stands in front.
function addSpeaker(sentences, name) {
  const index = sentences.findIndex(s => s.includes("”"));
  if (index < 0) return {before: `${name}: `};
  const sentence = sentences[index], end = sentence.indexOf("”") + 1, rest = sentence.slice(end).trim();
  if (rest && !rest.startsWith("“")) return {before: `${name}: `};
  return {index, end, text: `${sentence[end - 2] === "," ? "" : ","} ${name} said.`};
}

function render(paragraph, number) {
  const version = settings.short ? "short" : "original", sentences = paragraph[version];
  const box = make("div", "", {className: "paragraph"});
  box.dataset.number = number;
  const speaker = settings.speakers && paragraph.speaker ? addSpeaker(sentences, nameAt(paragraph.speaker, number, "usual")) : {};
  let line;
  sentences.forEach((sentence, index) => {
    if (index === 0 || (settings.breaks && index % 4 === 0)) box.append(line = make("p"));
    if (index === 0 && speaker.before) line.append(make("span", speaker.before, {className: "added"}));
    const marks = settings.names === "written" ? [] : paragraph.marks[version].filter(m => m[0] === index);
    const span = make("span", "", {className: "sentence"}), words = settings.modern ? paragraph.words : {};
    if (speaker.index === index) {
      addSentence(span, sentence.slice(0, speaker.end), marks.filter(m => m[2] <= speaker.end), words, number);
      span.append(make("span", speaker.text, {className: "added"}));
      addWords(span, sentence.slice(speaker.end), words);
    } else addSentence(span, sentence, marks, words, number);
    line.append(span, " ");
  });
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
  Object.assign(root.dataset, {theme: settings.theme, layout: settings.layout, focus: settings.focus});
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
  const text = target.closest(".new") ? `Original word: ${target.closest(".new").dataset.old}`
    : target.closest(".who") ? nameAt(target.closest(".who").dataset.id, numberOf(target), "names") : "";
  if (!text) return hideBubble();
  bubble.textContent = text;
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
  popup.style.bottom = below ? "auto" : `${innerHeight - place.top + 10}px`;
}
$("#popup").onclick = e => { if (e.target === $("#popup")) $("#popup").close(); };  // a click next to it

async function explain({text, number, person, isSelection, place}) {
  const body = make("div"), add = (tag, content, props) => { const e = make(tag, content, props); body.append(e); return e; };
  $("#popup-title").textContent = person ? nameAt(person.id, number, "usual") : text;
  $("#popup-body").replaceChildren(body);
  $("#popup").showModal();
  placePopup(place);

  if (!person && /^[\p{L}’-]+$/u.test(text)) await addDictionary(add, text, number);
  if (person || isSelection) await addStory(add, person?.id || text, number);
  else add("button", "Who or what is this?", {onclick: e => { e.target.remove(); addStory(add, text, number); }});
}

async function addDictionary(add, text, number) {
  const words = partOf(number).paragraphs[number - partOf(number).first].words, base = text.toLowerCase().replace(/’s$/, "");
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
  if (!word && !marked) return;
  hideBubble();
  const number = numberOf(target);
  explain({text: target.closest(".new")?.dataset.old || word?.textContent, number, person: marked && people[marked.dataset.id],
           place: (marked || word).getClientRects()[0]});
}

page.addEventListener("click", e => { if (getSelection().isCollapsed && e.target.closest(".paragraph")) explainWord(e.target); });

let selected;
document.addEventListener("selectionchange", () => {
  const selection = getSelection(), box = selection.anchorNode?.parentElement?.closest(".paragraph"), text = selection.toString().trim();
  const place = box && selection.getRangeAt(0).getBoundingClientRect(), ask = $("#ask");
  selected = box && text && text.length <= 200 ? {text, number: Number(box.dataset.number), isSelection: true, place} : null;
  ask.hidden = !selected;
  if (!selected) return;
  ask.style.left = `${Math.max(12, Math.min(place.left, innerWidth - ask.offsetWidth - 12))}px`;
  ask.style.top = `${Math.min(place.bottom + 10, innerHeight - 60)}px`;
});
$("#ask").onclick = () => explain(selected);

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

async function showQuote(number) {
  returnTo ??= {place: current, read: lastRead()};
  $("#return").hidden = false;
  if (isNarrow()) openPanel("questions", false);
  await goTo(number);
  const box = page.querySelector(`[data-number="${number}"]`);
  box.classList.add("found");
  setTimeout(() => box.classList.remove("found"), 3000);
}
$("#return").onclick = async () => { $("#return").hidden = true; await goTo(returnTo.place); returnTo = null; };

async function* readLines(response) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  for (let rest = "", done = false; !done;) {
    const chunk = await reader.read(), lines = (rest + (chunk.value || "")).split("\n");
    rest = lines.pop();
    done = chunk.done;
    yield* lines.map(line => JSON.parse(line));
  }
}

const chapterOf = number => book.chapters.find(c => c.parts.at(-1)[1] >= number).title;

async function askBook(question, paragraph, note = "") {
  const box = make("article"), steps = make("ol"), add = (...content) => box.append(make(...content));
  const say = text => steps.append(make("li", text));
  const title = make("h3", question);
  if (note) title.append(make("small", note));
  box.append(title, steps);
  $("#answers").prepend(box);
  say("Thinking about your question…");
  try {
    const response = await fetch(`/api/books/${bookId}/ask`, {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question, paragraph})});
    if (!response.ok) throw new Error("This question can't be asked here.");
    let answered = false;
    for await (const {step, error, answer, quotes} of readLines(response)) {
      if (error) throw new Error(error);
      if (step) { say(`${step}…`); continue; }
      answered = true;
      steps.remove();
      add("p", answer);
      for (const {paragraph, text} of quotes) {
        const quote = make("button", `“${text}”`, {className: "quote", onclick: () => showQuote(paragraph)});
        quote.append(make("small", `Show it in ${chapterOf(paragraph)}`));
        box.append(quote);
      }
      add("p", "Written by AI from what you have read so far. It can be wrong.", {className: "note"});
    }
    if (!answered) throw new Error("The answer stopped. Please ask again.");
  } catch (error) {
    steps.remove();
    add("p", error.message);
  }
}

let isAsking = false;
async function askOne(...asked) {  // one question at a time
  if (isAsking) return;
  isAsking = true;
  for (const button of $("#questions").querySelectorAll("form button, #examples button")) button.disabled = true;
  await askBook(...asked);
  for (const button of $("#questions").querySelectorAll("form button, #examples button")) button.disabled = false;
  isAsking = false;
}

$("#question-form").onsubmit = event => {
  event.preventDefault();
  const question = $("#question").value.trim();
  if (!question || isAsking) return;
  $("#question").value = "";
  askOne(question, returnTo?.read ?? lastRead());
};

function showExamples({demo, examples}) {
  $("#question-form").hidden = demo;
  $("#examples").hidden = !demo;
  for (const {question, paragraph} of examples.filter(example => example.book === Number(bookId))) {
    const button = make("button", question, {onclick: () => askOne(question, paragraph, `Recorded example, asked in ${chapterOf(paragraph)}`)});
    button.append(make("small", `Tells the story up to ${chapterOf(paragraph)}`));
    $("#examples").append(button);
  }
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
  if (!isVisible(sentence)) {
    if (isPaged()) goToPage(Math.floor((sentence.getClientRects()[0].left - page.getBoundingClientRect().left + page.scrollLeft + 1) / pageWidth()));
    else sentence.scrollIntoView({block: "center"});
  }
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

// On small screens the panels lie over the text, one at a time. The settings and the questions share a place.
const PANELS = ["sidebar", "settings", "questions"];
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
  if (name === "questions" && !$("#questions").hidden) $("#question").focus();
  if (!isNarrow()) localStorage.setItem("sidebar", document.documentElement.dataset.sidebar);
};
for (const name of ["settings", "questions"]) $(`#close-${name}`).onclick = () => { openPanel(name, false); $(`#toggle-${name}`).focus(); };
$("#reading").addEventListener("click", event => {  // a tap next to the open panel only closes it
  if (!isNarrow() || event.target.closest("header") || PANELS.every(name => $(`#${name}`).hidden)) return;
  event.stopPropagation();
  for (const name of PANELS) openPanel(name, false);
}, true);

document.addEventListener("keydown", event => {
  if ($("#popup").open || event.ctrlKey || event.altKey || event.metaKey) return;
  if (event.key === "Escape") { hideBubble(); for (const name of ["settings", "questions"]) if (!$(`#${name}`).hidden) $(`#close-${name}`).click(); }
  if (event.target.closest("input, textarea")) return;
  const step = {ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1}[event.key];
  if (step) { event.preventDefault(); turn(step); }
  const lines = {ArrowDown: 1, ArrowUp: -1}[event.key];
  if (lines && !isPaged()) { event.preventDefault(); page.scrollTop += lines * 80; }
  if (event.key === "Enter" && event.target.closest(".who, .new")) explainWord(event.target);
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
page.addEventListener("scroll", () => { if (!isPaged() && part) { hideBubble(); current = findCurrent(); showPlace(); fillPage(); } });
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
  book = await getJson(`/api/books/${bookId}`);
  document.title = book.title;
  people = Object.fromEntries(book.characters.map(c => [c.id, c]));
  parts = book.chapters.flatMap(c => c.parts);
  $("#book-title").textContent = book.title;
  $("#book-author").textContent = book.author;
  fillChapters();
  showExamples(await getJson("/api/settings"));
  openPanel("sidebar", !isNarrow() && localStorage.getItem("sidebar") !== "closed");
  showSettings();
  applyLook();
  await document.fonts.load(`20px "${settings.font}"`);
  const saved = Math.min(parts.at(-1)[1], Number(localStorage.getItem(`position:${bookId}`) || 0));
  await openPart(Math.max(0, parts.findIndex(([a, b]) => a <= saved && saved <= b)), saved);
} catch (error) {
  page.textContent = `The book can't be opened. ${error.message}`;
}
