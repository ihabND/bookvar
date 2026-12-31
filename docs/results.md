# Results

`python evaluate.py report` writes this page from the files in `eval/results`. Each share comes with its 95% range
(Wilson): with a small sample, the true value can be anywhere in it. Bad results are here too.

## Who is meant, and who speaks

Compared with labels that people made: [LitBank](https://github.com/dbamman/litbank) for "he" and "she", and
[PDNC](https://github.com/Priya22/project-dialogism-novel-corpus) for speakers. LitBank covers only about the first
2,000 words of a book. "As prepared" means the books as readers see them. They were mostly prepared with Claude Haiku 5.5.
The other rows are models that run on one computer, asked again for the same text.

| What | Model | Result | Share | 95% range |
|---|---|---|---|---|
| Hints that show only what the book has said, Alice's Adventures in Wonderland | as prepared | 1,046 of 1,046 | 100% | 99% to 100% |
| Added speakers that are right, Alice's Adventures in Wonderland | as prepared | 32 of 32 | 100% | 89% to 100% |
| Added speakers where PDNC has speech, Alice's Adventures in Wonderland | as prepared | 32 of 44 | 73% | 58% to 84% |
| Speech without a named speaker that gets one, Alice's Adventures in Wonderland | as prepared | 5 of 7 | 71% | 36% to 92% |
| He and she with the right name, Alice's Adventures in Wonderland | as prepared | 76 of 78 | 97% | 91% to 99% |
| He and she that get a name, Alice's Adventures in Wonderland | as prepared | 77 of 78 | 99% | 93% to 99% |
| Hints that show only what the book has said, The strange case of Dr. Jekyll and Mr. Hyde | as prepared | 538 of 538 | 100% | 99% to 100% |
| Hints that show only what the book has said, Crime and Punishment | as prepared | 6,267 of 6,267 | 100% | 99% to 100% |
| Hints that show only what the book has said, A Portrait of the Artist as a Young Man | as prepared | 2,374 of 2,374 | 100% | 99% to 100% |
| He and she with the right name, A Portrait of the Artist as a Young Man | as prepared | 88 of 97 | 91% | 83% to 95% |
| He and she that get a name, A Portrait of the Artist as a Young Man | as prepared | 97 of 129 | 75% | 67% to 82% |

<details><summary>Mistakes of as prepared: 23 of 23</summary>

- **Alice's Adventures in Wonderland**, not labelled as speech: “Either the well was very deep, or she fell very slowly, for she had plenty of time as she went down to look about her and to wonder what was going to happen next. First, she tried to look down and mak” The app says Alice, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: “However, this bottle was not marked “poison,” so Alice ventured to taste it, and finding it very nice, (it had, in fact, a sort of mixed flavour of cherry-tart, custard, pine-apple, roast turkey, toff” The app says Alice, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: ““How doth the little crocodile Improve his shining tail, And pour the waters of the Nile On every golden scale!” The app says Alice, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: ““How cheerfully he seems to grin, How neatly spread his claws, And welcome little fishes in With gently smiling jaws!”” The app says Alice, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: ““Fury said to a mouse, That he met in the house, ‘Let us both go to law: I will prosecute you.—Come, I’ll take no denial; We must have a trial: For really this morning I’ve nothing to do.’ Said the mo” The app says Mouse, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: ““’Tis the voice of the Lobster; I heard him declare, “You have baked me too brown, I must sugar my hair.” As a duck with its eyelids, so he with his nose Trims his belt and his buttons, and turns out ” The app says Alice, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: ““I passed by his garden, and marked, with one eye, How the Owl and the Panther were sharing a pie—”” The app says Alice, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: ““Beautiful Soup, so rich and green, Waiting in a hot tureen! Who for such dainties would not stoop? Soup of the evening, beautiful Soup! Soup of the evening, beautiful Soup! Beau—ootiful Soo—oop! Beau” The app says Mock Turtle, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: ““Beautiful Soup! Who cares for fish, Game, or any other dish? Who would not give all else for two p ennyworth only of beautiful Soup? Pennyworth only of beautiful Soup? Beau—ootiful Soo—oop! Beau—ooti” The app says Mock Turtle, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: ““Soo—oop of the e—e—evening, Beautiful, beautiful Soup!”” The app says Mock Turtle, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: ““The Queen of Hearts, she made some tarts, All on a summer day: The Knave of Hearts, he stole those tarts, And took them quite away!”” The app says White Rabbit, the label says nobody.
- **Alice's Adventures in Wonderland**, not labelled as speech: ““They told me you had been to her, And mentioned me to him: She gave me a good character, But said I could not swim.” The app says White Rabbit, the label says nobody.
- **Alice's Adventures in Wonderland**, pronoun: ““And what an ignorant little girl [she]’ll think me for asking!” The app says Alice, the label says Ma am.
- **Alice's Adventures in Wonderland**, pronoun: “just begun to dream that she was walking hand in hand with Dinah, and saying to [her] very earnestly, “Now, Dinah, tell me the truth: did you eve” The app says Dinah, the label says Alice.
- **A Portrait of the Artist as a Young Man**, pronoun: “[He] crept about from point to point on the fringe of his line, ” The app says Stephen, the label says Nasty Roche.
- **A Portrait of the Artist as a Young Man**, pronoun: “le when she had said goodbye she had put up her veil double to her nose to kiss [him]: and her nose and eyes were red.” The app says Stephen, the label says Mrs Dedalus.
- **A Portrait of the Artist as a Young Man**, pronoun: “And [his] father had given him two five-shilling pieces for pocket mo” The app says Mr Dedalus, the label says Stephen Dedalus.
- **A Portrait of the Artist as a Young Man**, pronoun: “And [his] father had told him if he wanted anything to write home to ” The app says Mr Dedalus, the label says Stephen Dedalus.
- **A Portrait of the Artist as a Young Man**, pronoun: “And his father had told him if he wanted anything to write home to [him] and, whatever he did, never to peach on a fellow.” The app says Stephen, the label says Mr Dedalus.
- **A Portrait of the Artist as a Young Man**, pronoun: “A fellow asked [him] to give it one last: but he walked on without even answerin” The app says Stephen, the label says Rody Kickham.
- **A Portrait of the Artist as a Young Man**, pronoun: “A fellow asked him to give it one last: but [he] walked on without even answering the fellow.” The app says Stephen, the label says Rody Kickham.
- **A Portrait of the Artist as a Young Man**, pronoun: “Simon Moonan told [him] not to because the prefect was looking.” The app says Stephen, the label says Rody Kickham.
- **A Portrait of the Artist as a Young Man**, pronoun: “Once he had washed his hands in the lavatory of the Wicklow Hotel and [his] father pulled the stopper up by the chain after and the dir” The app says Mr Dedalus, the label says Stephen Dedalus.

</details>

Measured on 2026-12-31.

## Search

Questions about two novels, with the paragraphs that answer them chosen by hand. It counts if one search shows one of
these paragraphs. The agent can search again.

| What | Model | Result | Share | 95% range |
|---|---|---|---|---|
| One search finds the right passage | bge-m3 | 10 of 16 | 62% | 39% to 82% |

<details><summary>Mistakes of bge-m3: 6 of 6</summary>

- **Where did Raskolnikov hide the things he stole?**
- **Where did he get the weapon for the murder?**
- **How does Sonia earn money for her family?**
- **Why did the police send for Raskolnikov?**
- **What did Raskolnikov do with the money from his mother?**
- **What did Mr. Hyde do to the little girl?**

</details>

Measured on 2026-12-31.
