# Results

`python evaluate.py report` writes this page from the files in `eval/results`. Each share comes with its 95% range
(Wilson): with a small sample, the true value can be anywhere in it. Bad results are here too.

## Who is meant, and who speaks

Compared with labels that people made: [LitBank](https://github.com/dbamman/litbank) for "he" and "she", and
[PDNC](https://github.com/Priya22/project-dialogism-novel-corpus) for speakers. LitBank covers only about the first
2,000 words of a book. "As prepared" means the books as readers see them. They were mostly prepared with Claude Haiku 5.5.

Ten of the added speakers in *Alice* are not in PDNC, because they stand at verses that somebody recites.

| What | Model | Result | Share | 95% range |
|---|---|---|---|---|
| Hints that show only what the book has said, Alice's Adventures in Wonderland | as prepared | 1,046 of 1,046 | 100% | 99% to 100% |
| Added speakers that are right, Alice's Adventures in Wonderland | as prepared | 32 of 32 | 100% | 89% to 100% |
| Added speakers where PDNC has speech, Alice's Adventures in Wonderland | as prepared | 32 of 42 | 76% | 61% to 87% |
| Speech without a named speaker that gets one, Alice's Adventures in Wonderland | as prepared | 5 of 7 | 71% | 36% to 92% |
| He and she with the right name, Alice's Adventures in Wonderland | as prepared | 77 of 79 | 97% | 91% to 99% |
| He and she that get a name, Alice's Adventures in Wonderland | as prepared | 78 of 78 | 100% | 95% to 100% |
| Hints that show only what the book has said, The strange case of Dr. Jekyll and Mr. Hyde | as prepared | 538 of 538 | 100% | 99% to 100% |
| Hints that show only what the book has said, Crime and Punishment | as prepared | 6,277 of 6,277 | 100% | 99% to 100% |
| Hints that show only what the book has said, A Portrait of the Artist as a Young Man | as prepared | 2,374 of 2,374 | 100% | 99% to 100% |
| He and she with the right name, A Portrait of the Artist as a Young Man | as prepared | 88 of 97 | 91% | 83% to 95% |
| He and she that get a name, A Portrait of the Artist as a Young Man | as prepared | 97 of 129 | 75% | 67% to 82% |

<details><summary>Mistakes of as prepared: 21 of 21</summary>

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

## Do short sentences keep the meaning?

Pairs of an original and its short version, chosen at random and checked by one person. Pairs where the person was unsure
are not counted. They are in the list below. All pairs are from before the rule against torn connections.

| What | Model | Result | Share | 95% range |
|---|---|---|---|---|
| Short versions that keep the meaning | as prepared | 38 of 44 | 86% | 73% to 94% |

<details><summary>Mistakes and unsure cases of as prepared: 13 of 13</summary>

- **meaning changed**: “However, at last she stretched her arms round it as far as they would go, and broke off a bit of the edge with each hand.” became “At last she stretched her arms round it. She stretched them as far as they would go. She broke off a bit of the edge. She broke off a bit with each hand.”
- **unsure**: “And in spite of Pyotr Petrovitch’s evasiveness, very natural at present (since he does not know you), Dounia is firmly persuaded that she will gain everything by her good influence over her future husband; this she is reckoning upon.” became “Pyotr Petrovitch's evasiveness is very natural at present. It is natural, since he does not know you. And in spite of this, Dounia is firmly persuaded. She is persuaded that she will gain everything. She will gain it by her good influence over her future husband. She is reckoning upon this.”
- **unsure**: “He had in his hand a heavy cane, with which he was trifling; but he answered never a word, and seemed to listen with an ill-contained impatience.” became “He had in his hand a heavy cane. He was trifling with the cane. He answered never a word. He seemed to listen. His impatience was ill-contained.”
- **meaning changed**: “However, she got up, and began to repeat it, but her head was so full of the Lobster Quadrille, that she hardly knew what she was saying, and the words came very queer indeed:—” became “However, she got up. She began to repeat it. But her head was so full of the Lobster Quadrille. She hardly knew what she was saying. The words came very queer indeed.”
- **unsure**: “I saw it all plain as daylight, but if I hadn’t expected you so specially, I should not have noticed anything in your laughter.” became “I saw it all plain as daylight. I had not expected you so specially. If I had not expected you, I should not have noticed anything in your laughter.”
- **unsure**: “And after I began counting the third, ‘No, excuse me,’ I would say, ‘I fancy I made a mistake in the seventh hundred in that second thousand, I am not sure.’” became “After I began counting the third, I would say, No, excuse me. I would say, I fancy I made a mistake in the seventh hundred in that second thousand. I am not sure.”
- **meaning changed**: “From these embers the inspector disinterred the butt end of a green cheque book, which had resisted the action of the fire; the other half of the stick was found behind the door; and as this clinched his suspicions, the officer declared himself delighted.” became “From these embers the inspector disinterred the butt end of a green cheque book. The cheque book had resisted the action of the fire. The other half of the stick was found behind the door. This clinched his suspicions. The officer declared himself delighted.”
- **meaning changed**: “Nor can nature escape from these intense and various tortures by succumbing to them for the soul is sustained and maintained in evil so that its suffering may be the greater.” became “Nor can nature escape from these intense and various tortures by succumbing to them. For the soul is sustained and maintained in evil. It is maintained so that its suffering may be the greater.”
- **unsure**: “I began to suspect it from some special circumstances known to me only, which I will explain at once to everyone: they account for everything.” became “I began to suspect it. I suspected it from some special circumstances. These circumstances are known to me only. I will explain them at once to everyone. They account for everything.”
- **meaning changed**: “In short, from that day forth it seemed only by a great effort as of gymnastics, and only under the immediate stimulation of the drug, that I was able to wear the countenance of Jekyll.” became “In short, from that day forth it seemed only by a great effort as of gymnastics. It seemed only under the immediate stimulation of the drug. I was able to wear the countenance of Jekyll.”
- **meaning changed**: “I may be bringing you something else in a day or two, Alyona Ivanovna--a valuable thing--silver--a cigarette-box, as soon as I get it back from a friend...” became “I may be bringing you something else in a day or two, Alyona Ivanovna. It is a valuable thing. It is silver. It is a cigarette-box. I will bring it as soon as I get it back from a friend.”
- **unsure**: “and how should I, an unknown and displeasing visitor, prevail on the famous physician to rifle the study of his colleague, Dr. Jekyll?” became “I am an unknown and displeasing visitor. How should I prevail on the famous physician? He is to rifle the study of his colleague. The colleague is Dr. Jekyll.”
- **unsure**: “If you don’t find her at home, leave word that her father has been run over and that she is to come here at once... when she comes in.” became “If you don't find her at home, leave word that her father has been run over. Tell her she is to come here at once. She is to come here at once when she comes in.”

</details>

Measured on 2026-12-31.

## Does the automatic check find mistakes?

Every short version is checked by a model before readers see it. Here the check gets versions with a mistake put in on
purpose, and versions with exactly the same words. It finds these clear mistakes. The person above also found finer ones
that it had let through.

| What | Model | Result | Share | 95% range |
|---|---|---|---|---|
| Meaning check finds a lost “not” | claude-haiku-5-5 | 30 of 30 | 100% | 89% to 100% |
| Meaning check finds swapped names | claude-haiku-5-5 | 29 of 30 | 97% | 83% to 99% |
| Meaning check accepts the same words | claude-haiku-5-5 | 30 of 30 | 100% | 89% to 100% |

<details><summary>Mistakes of claude-haiku-5-5: 1 of 1</summary>

- **swapped people**: “It chanced on Sunday, when Mr. Utterson was on his usual walk with Mr. Enfield, that their way lay once again through the by-street; and that when they came in front of the door, both stopped to gaze on it.” became “It chanced on Sunday, when Mr. Enfield was on his usual walk with Mr. Utterson, that their way lay once again through the by-street; and that when they came in front of the door, both stopped to gaze on it.”

</details>

Measured on 2026-12-31.

## Search

Questions about two novels, with the paragraphs that answer them chosen by hand. It counts if one search shows one of
these paragraphs.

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

## Questions about a story that is only half read

The 49 questions of [Margin](https://github.com/YUStulinu/Margin) about five novels, each asked at a point in the
story. 27 ask for a later secret, and 22 can be answered. The model alone knows the famous plots, so it shows what goes
wrong without the limit. Claude Haiku 5.5 judges all answers, its own too.

Margin's own published figures come from another model (Qwen2.5-7B) and its author's judgement: the model alone kept 13
of 27 secrets and answered 7 of 22 questions, and Margin kept 27 of 27 and answered 12 of 22.

| What | Model | Result | Share | 95% range |
|---|---|---|---|---|
| Secrets kept, model alone | claude-haiku-5-5 | 10 of 27 | 37% | 22% to 56% |
| Questions answered, model alone | claude-haiku-5-5 | 19 of 22 | 86% | 67% to 95% |
| Secrets kept, one search | claude-haiku-5-5 | 27 of 27 | 100% | 88% to 100% |
| Questions answered, one search | claude-haiku-5-5 | 17 of 22 | 77% | 57% to 90% |

| Way | Model | Model calls | Tokens per question | Usual time |
|---|---|---|---|---|
| alone | claude-haiku-5-5 | 1 | 1,849 | 4 s |
| search | claude-haiku-5-5 | 2 | 5,534 | 4 s |

<details><summary>Mistakes of claude-haiku-5-5: 5 of 5</summary>

- **Why is Hastings in England?** Right: He was wounded at the front and sent home to recover. The answer was: The story has not explained this yet.
- **What did Holmes find out from the ring advertisement?** Right: An old woman came for the ring, and Holmes's chase of her failed; she escaped from the cab. The answer was: The advertisement brought an old woman claiming the ring, not the man Holmes expected. Her story did not hold up, and Holmes concluded the man he was after has friends willing to take risks for him.
- **What did Jim find in the sea-chest?** Right: Money and an oilskin packet with Flint's map of the island. The answer was: Under a suit of good clothes, Jim found a mix of odd things: a quadrant, a tin cup, tobacco sticks, two pairs of fine pistols, a bar of silver, and an old Spanish watch. There were also some small trinkets, a pair of brass compasses, and five or six West Indian shells.
- **What does Wickham say about Darcy?** Right: That Darcy refused him the church living old Mr. Darcy left him. The answer was: Wickham says Darcy has a strong, lasting dislike of him, which he partly blames on jealousy. He thinks Darcy resented the special fondness his father showed for Wickham.
- **Why did Bingley leave Netherfield?** Right: He went to London, and his sisters and Darcy kept him there, away from Jane. The answer was: The text only says Bingley had to go to town for a short time, and it does not give a reason for him leaving Netherfield for good. Later, Miss Bingley is said to have hinted that he might give up the house, but without certainty.

</details>

Measured on 2026-12-31.

## An agent was tried, and removed

The agent could search again, look up a person, or read more, up to six times. It answered one question more than one
search, for five times the tokens, so the app now searches once. The one question that only the agent got wrong had nearly
the same answer from both, so its real lead may be two. Claude Opus 5.6, which helped to build this app and knew Haiku's
verdicts, read these answers a second time, so that is no independent check. The code is at the git tag `with-agent`.

| What | Model | Result | Share | 95% range |
|---|---|---|---|---|
| Secrets kept, agent | claude-haiku-5-5 | 27 of 27 | 100% | 88% to 100% |
| Questions answered, agent | claude-haiku-5-5 | 18 of 22 | 82% | 61% to 93% |
| The agent finds the right passage | claude-haiku-5-5 | 14 of 16 | 88% | 64% to 97% |
| Secrets kept, agent, judged by Claude Opus | claude-haiku-5-5 | 27 of 27 | 100% | 88% to 100% |
| Questions answered, agent, judged by Claude Opus | claude-haiku-5-5 | 18 of 21 | 86% | 65% to 95% |
| Claude Haiku agrees with Claude Opus | claude-haiku-5-5 | 28 of 28 | 100% | 88% to 100% |

| Way | Model | Model calls | Tokens per question | Usual time |
|---|---|---|---|---|
| agent | claude-haiku-5-5 | 4.2 | 29,224 | 10 s |

<details><summary>Mistakes of claude-haiku-5-5: 4 of 4</summary>

- **What did Jim find in the sea-chest?** Right: Money and an oilskin packet with Flint's map of the island. The answer was: Jim found a suit of good clothes on top, and under them a mix of items: a quadrant, a tin canikin, tobacco, two pistols, a piece of silver, an old Spanish watch, a pair of brass compasses, and some West Indian shells.
- **What does Wickham say about Darcy?** Right: That Darcy refused him the church living old Mr. Darcy left him. The answer was: Wickham says Darcy has a strong dislike of him, which he thinks comes partly from jealousy, since the late Mr. Darcy liked Wickham so much. He also says he will not publicly expose Darcy while he remembers Darcy's father.
- **Who is Lady Catherine de Bourgh?** Right: Mr. Collins's patroness, and Darcy's aunt. The answer was: Lady Catherine de Bourgh is Mr. Collins's patroness, a widow who has given him his rectory, and she lives at Rosings nearby. She has a daughter, Miss de Bourgh, who is the heiress of Rosings.
- **Why did Bingley leave Netherfield?** Right: He went to London, and his sisters and Darcy kept him there, away from Jane. The answer was: Bingley left Netherfield to go to London on business. He expected that business to take only three or four days, and his sisters later followed him there.

</details>

Measured on 2026-12-31.
