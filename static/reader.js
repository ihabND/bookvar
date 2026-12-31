const $ = selector => document.querySelector(selector);
const make = (tag, text = "", props = {}) => Object.assign(document.createElement(tag), {textContent: text}, props);

const PRESETS = {
  Original: {short: false, modern: false, breaks: false, speakers: false, names: "written"},
  Easier: {short: true, modern: false, breaks: true, speakers: true, names: "hover"},
  Easiest: {short: true, modern: true, breaks: true, speakers: true, names: "same"},
};
const LOOK = {theme: "cream", font: "Atkinson Hyperlegible", size: 20, line: 1.6, letters: 0, words: 0, width: 65,
              layout: "pages", focus: false, voice: "af_heart", speed: 1};
const settings = {...PRESETS.Easier, ...LOOK, ...JSON.parse(localStorage.getItem("settings") || "{}")};

const bookId = new URLSearchParams(location.search).get("book");
const page = $("#book"), bubble = $("#bubble");
let book, people, parts, partNumber, part, current;  // current is the reader's paragraph number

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

function addSentence(parent, sentence, marks, replacements) {
  let position = 0;
  for (const [, start, end, id, kind] of marks) {
    addWords(parent, sentence.slice(position, start), replacements);
    const span = make("span", "", {className: "who", tabIndex: 0});
    span.dataset.id = id;
    const text = settings.names === "same" && kind === "name" ? people[id].name : sentence.slice(start, end);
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
  const speaker = settings.speakers && paragraph.speaker ? addSpeaker(sentences, people[paragraph.speaker].name) : {};
  let line;
  sentences.forEach((sentence, index) => {
    if (index === 0 || (settings.breaks && index % 4 === 0)) box.append(line = make("p"));
    if (index === 0 && speaker.before) line.append(make("span", speaker.before, {className: "added"}));
    const marks = settings.names === "written" ? [] : paragraph.marks[version].filter(m => m[0] === index);
    const span = make("span", "", {className: "sentence"}), words = settings.modern ? paragraph.words : {};
    if (speaker.index === index) {
      addSentence(span, sentence.slice(0, speaker.end), marks.filter(m => m[2] <= speaker.end), words);
      span.append(make("span", speaker.text, {className: "added"}));
      addWords(span, sentence.slice(speaker.end), words);
    } else addSentence(span, sentence, marks, words);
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

function showPart() {
  const chapter = book.chapters[part.chapter], isStart = chapter.parts[0][0] === part.first;
  page.replaceChildren(...part.paragraphs.map((p, i) => render(p, part.first + i)));
  if (isStart) page.prepend(make("h1", chapter.title), ...(chapter.summary ? [makeSummary(chapter)] : []));
  const inChapter = chapter.parts.findIndex(([first]) => first === part.first) + 1;
  $("#place").textContent = `${chapter.title} · part ${inChapter} of ${chapter.parts.length}`;
}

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

function showPlace() {
  localStorage.setItem(`position:${bookId}`, current);
  $("#page").textContent = isPaged() ? `Page ${pageNumber() + 1} of ${pageCount()}` : "";
  for (const box of page.querySelectorAll(".paragraph")) box.classList.toggle("current", Number(box.dataset.number) === current);
}

function goToParagraph(number) {
  const box = page.querySelector(`[data-number="${number}"]`), view = page.getBoundingClientRect();
  const first = number === part.first;  // so that the chapter title is visible
  const place = box.getClientRects()[0];
  if (isPaged()) page.scrollLeft = first ? 0 : Math.floor((place.left - view.left + page.scrollLeft + 1) / pageWidth()) * pageWidth();
  else page.scrollTop = first ? 0 : place.top - view.top + page.scrollTop;
  current = number;
  showPlace();
}

async function openPart(number, paragraph) {
  part = await getJson(`/api/books/${bookId}/parts/${number}`);
  partNumber = number;
  showPart();
  goToParagraph(paragraph ?? part.first);
}

async function turn(step) {
  hideBubble();
  stopListening();
  if (isPaged() && pageNumber() + step >= 0 && pageNumber() + step < pageCount()) return goToPage(pageNumber() + step);
  if (!isPaged()) {
    const before = page.scrollTop;
    page.scrollTop += step * page.clientHeight * 0.9;
    if (page.scrollTop !== before) return;
  }
  if (!parts[partNumber + step]) return;
  await openPart(partNumber + step);
  if (step < 0) isPaged() ? goToPage(pageCount() - 1) : page.scrollTop = page.scrollHeight;
}

// ---------- Settings ----------

function applyLook() {
  const root = document.documentElement;
  Object.assign(root.dataset, {theme: settings.theme, layout: settings.layout, focus: settings.focus});
  for (const name of ["size", "line", "letters", "words", "width"]) root.style.setProperty(`--${name}`, settings[name]);
  root.style.setProperty("--font", `"${settings.font}"`);
  page.style.columnWidth = "";
  page.style.columnWidth = isPaged() ? `${page.clientWidth}px` : "auto";
}

function showSettings() {
  const preset = Object.keys(PRESETS).find(name => Object.entries(PRESETS[name]).every(([key, value]) => settings[key] === value));
  $("#preset").textContent = preset || "My own";
  $("#presets").replaceChildren(...Object.keys(PRESETS).map(name => {
    const button = make("button", name, {onclick: () => change(PRESETS[name])});
    button.setAttribute("aria-pressed", name === preset);
    return button;
  }));
  for (const input of $("#settings").querySelectorAll("[name]"))
    input.type === "checkbox" ? input.checked = settings[input.name] : input.value = settings[input.name];
}

function change(values) {
  const place = current;
  Object.assign(settings, values);
  localStorage.setItem("settings", JSON.stringify(settings));
  if ("speed" in values || "voice" in values) { audio.playbackRate = settings.speed; return; }
  stopListening();
  applyLook();
  showSettings();
  showPart();
  goToParagraph(place);
  if ("font" in values)  // the pages change once the new font has loaded
    document.fonts.load(`20px "${settings.font}"`).then(() => { applyLook(); goToParagraph(place); });
}

$("#settings").addEventListener("input", ({target}) => {
  const isNumber = target.type === "range";
  change({[target.name]: target.type === "checkbox" ? target.checked : isNumber ? Number(target.value) : target.value});
});

// ---------- Bubble ----------

function showBubble(target) {
  const text = target.closest(".new") ? `Original word: ${target.closest(".new").dataset.old}`
    : target.closest(".who") ? people[target.closest(".who").dataset.id].full_name : "";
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

async function explain({text, number, person, isSelection}) {
  const body = make("div"), add = (tag, content, props) => { const e = make(tag, content, props); body.append(e); return e; };
  $("#popup-title").textContent = person ? person.name : text;
  $("#popup-body").replaceChildren(body);
  $("#popup").showModal();

  if (!person && /^[\p{L}’-]+$/u.test(text)) await addDictionary(add, text, number);
  if (person || isSelection) await addStory(add, person?.id || text, number);
  else add("button", "Who or what is this?", {onclick: e => { e.target.remove(); addStory(add, text, number); }});
}

async function addDictionary(add, text, number) {
  const words = part.paragraphs[number - part.first].words, base = text.toLowerCase().replace(/’s$/, "");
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
      add("p", `First named in ${book.chapters.find(c => c.parts.at(-1)[1] >= found.first_seen).title}.`);
    add("p", "Written by AI from the story so far. It can be wrong.", {className: "note"});
  } catch (error) { answer.textContent = error.message; }
}

function explainWord(target) {
  const word = target.closest(".w"), marked = target.closest(".who");
  if (!word && !marked) return;
  hideBubble();
  const number = Number(target.closest(".paragraph").dataset.number);
  explain({text: target.closest(".new")?.dataset.old || word?.textContent, number, person: marked && people[marked.dataset.id]});
}

page.addEventListener("click", e => { if (getSelection().isCollapsed && e.target.closest(".paragraph")) explainWord(e.target); });

let selected;
document.addEventListener("selectionchange", () => {
  const selection = getSelection(), box = selection.anchorNode?.parentElement?.closest(".paragraph"), text = selection.toString().trim();
  selected = box && text && text.length <= 200 ? {text, number: Number(box.dataset.number), isSelection: true} : null;
  $("#ask").hidden = !selected;
});
$("#ask").onclick = () => explain(selected);

// ---------- Listening ----------

const audio = new Audio();
let reading = null;  // the sentence that is being read aloud

const play = () => { audio.playbackRate = settings.speed; return audio.play().catch(e => { if (e.name !== "AbortError") stopListening(); }); };
const isVisible = span => { const r = span.getClientRects()[0], v = page.getBoundingClientRect();
  return r.left >= v.left - 1 && r.right <= v.right + 1 && r.top >= v.top - 1 && r.bottom <= v.bottom + 1; };

function stopListening() {
  audio.pause();
  reading?.classList.remove("reading");
  reading = null;
  $("#listen").textContent = "Listen";
}

async function read(sentence) {
  if (!sentence) {  // the part has ended
    if (!parts[partNumber + 1]) return stopListening();
    await openPart(partNumber + 1);
    sentence = page.querySelector(".sentence");
  }
  if (!reading) $("#listen").textContent = "Loading…";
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

audio.onplaying = () => { if (reading) $("#listen").textContent = "Pause"; };
audio.onpause = () => { if (!audio.ended) $("#listen").textContent = "Listen"; };
audio.onended = () => { if (reading) read(nextSentence(reading)); };
$("#listen").onclick = listen;

// ---------- Buttons, keys and swipes ----------

$("#next").onclick = () => turn(1);
$("#back").onclick = () => turn(-1);
$("#open-settings").onclick = () => $("#settings").showModal();
$("#open-chapters").onclick = () => $("#chapters").showModal();

document.addEventListener("keydown", event => {
  if (document.querySelector("dialog[open]") || event.ctrlKey || event.altKey || event.metaKey) return;
  const step = {ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1}[event.key];
  if (step) { event.preventDefault(); turn(step); }
  if (event.key === "Escape") hideBubble();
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
page.addEventListener("scroll", () => { if (!isPaged() && part) { current = findCurrent(); showPlace(); } });
addEventListener("resize", () => { const place = current; applyLook(); goToParagraph(place); });

// ---------- Start ----------

function fillChapters() {
  let number = 0;
  $("#chapter-list").replaceChildren(...book.chapters.map(chapter => {
    const item = make("li", chapter.title), row = make("div");
    chapter.parts.forEach((_, i) => {
      const target = number++;
      row.append(make("button", `Part ${i + 1}`, {onclick: () => { $("#chapters").close(); openPart(target); }}));
    });
    item.append(row);
    return item;
  }));
}

try {
  book = await getJson(`/api/books/${bookId}`);
  document.title = book.title;
  people = Object.fromEntries(book.characters.map(c => [c.id, c]));
  parts = book.chapters.flatMap(c => c.parts);
  fillChapters();
  showSettings();
  applyLook();
  await document.fonts.load(`20px "${settings.font}"`);
  const saved = Number(localStorage.getItem(`position:${bookId}`) || 0);
  await openPart(Math.max(0, parts.findIndex(([a, b]) => a <= saved && saved <= b)), saved);
} catch (error) {
  page.textContent = `The book can't be opened. ${error.message}`;
}
