# A better reading of ህላዌ እግዚአብሔር, 1 January 2027

**Put into the app on 1 January 2027, after the lead approved it.** First it was only a test: the lead asked to read the three pages again and see the
differences. "Reading in the app" below means the old one.

**How it was read before.** A program guessed each letter from a picture of the page (OCR). In this book it nearly always took እ for አ, and often ለ for ስ.

**How it was read now.** The PDF still holds the typed letters, in two old Amharic fonts (Washra). Normal programs see strange signs there, which is
why the first reading used the picture. Each sign stands for one letter, so a table of 189 signs gives the exact text, with no guessing.

## Result

Compared on the 71 printed lines with Amharic text (the third page has only a web address).

| | Wrong letters | Words with a mistake |
|---|---|---|
| Reading in the app | 140 of 3,141 (4.5%) | 134 of 753 (18%) |
| Picture reading again, five settings (300 to 600 dpi) | 4.2% to 4.8% | 17% to 19% |
| **The typed letters** | **none found** | **none found** |

- 62 of the 71 lines change. 95 of the changes are only አ that should be እ.
- **God's name** is wrong in the old reading every time, and right in the new one.
- **One sentence says the opposite.** Page 1: «ሥራውንም እያዩ ፈጣሪያቸውን አላወቁም», "while seeing His work, they did not know their Creator".
  The old reading has «አያዩ», "they do not see".
- **Eight Bible references are wrong in the old reading:** Exodus 3፣6, Romans 1፤19-20, Acts 17፤26-29, Leviticus 19፤2, Revelation 16፤7, Jeremiah 23፤23, Psalm 89፤1-2 and
  Isaiah 44፤6. Four questions lost their question mark.
- The first lines also held rubbish made from the English title and the web address.

## How the table was checked

1. Matching the signs with the old reading gave a first letter for nearly every sign. This alone is not enough: for እ it gave አ.
2. The font keeps its letters in the order of the alphabet. That settled the doubtful signs, such as እ between ኤ and ኦ.
3. Every sign was cut out of the page and compared by eye with its letter.
4. All 71 printed lines were compared by eye with the new text. No difference was found.
5. ምስጢረ ሜሮን uses the same fonts, and the table reads it without an unknown sign.

**Only Claude did steps 3 and 4.** A person should check some lines: `backend/data/exports/reading-check-halewotegziabher.html` shows each printed line above
both readings. It stays on the laptop, because Git leaves that folder out.

Three words look like the book's own typing mistakes and are kept as printed: «ነእርሱ ዘንድ», «ክንውን ሰንመለከት», «እንደሆን».

## What this means for the other books

- **ምስጢረ ሜሮን can be read the same way.** Its old reading has a mistake in 56 of 688 words (8%). The typed letters also say «መወለዱ» on page 1, which
  is the waiting word correction for that page.
- **The scanned books cannot.** አሠርቱ ትእዛዛት, የንስሐ ሕይወት, ሰማዕትነት አያምልጣችሁ and ሃይማኖተ አበው have no typed letters inside. Sharper pictures
  did not help here, so they need another way. ጸሎት was already read from its typed letters, except for its picture pages.

## Put into the app

The lead asked to keep the old reading, test before and after, and undo it if answers get worse. **Judged by Claude alone.**

**Search.** Everything needed is sent for all 69 test questions, before and after. In the older set (gold v4) the right passage comes first 25 times and not 26. In that
question God's name is misspelled the way the old scan had it.

**Answers.** Only 11 of the 72 older questions ever read this book. They were asked three times with each text, together with 7 new ones: 3 older questions with God's
name spelled right, and 4 about sentences that the old reading had wrong. The four were chosen for that reason, so they show the repair and not
the general quality.

| | Old text | New text |
|---|---|---|
| **The 4 questions about wrong sentences** | 1 of 12 answers right | 12 of 12 right |
| - what Solomon says | 3 times the opposite («አያዩ», they do not see) | 3 times right |
| - creation from not being | 3 times a word without meaning | 3 times right |
| - verses on God's eternity | 1 right, 2 with "889፤1-2" and "4426" | 3 times right |
| - the verse in Revelation | the verse was never named | 16፤7, 3 times |
| **Main test, questions 4, 17, 31, 35**, 4 and 31 asked 7 and 8 times | 51 of 51 points | 48 of 51 points |
| Outside questions declined (3) | 9 of 9 | 9 of 9 |

- **The main test lost three small points:** question 4 left out one point once, question 31 two different points, once each. No wrong claim was found.
  Question 4 no longer gets this book at all, so its miss is chance. For question 31 chance is likely but not proven.
- **The score** counts the first new try: 94 of 101 points and 31 of 37 complete, one point less than on 31 December, because of question 4.
- God's name is now right in the answers and in the source text that readers see.
- **Decision: kept.** It stops wrong statements; the cost is a few points left out now and then.

Results: `answer-test-results-2027-01-01-new-reading.json`.

**What changed in the app.** The stored text, its 5 passages (same numbers), 7 search units (there were 9), the page highlights and both search indexes. The PDF
cuts words at the line end without a mark, so 32 words are joined from a list in `data/layouts/halewotegziabher.json`, which a person should check once. Five test
quotes that had copied the misspelling were corrected; questions and expected points were not touched. The seventh word correction is marked `no_longer_needed`.

**To undo it:** `data/replaced/README.md`. The old files and indexes are kept.

## The table

Font sign number and letter. `WashraPrimary`:

8 ። · 9 ( · 10 ) · 14 - · 15 . · 16 / · 17 0 · 18 1 · 19 2 · 20 3 · 21 4 · 22 5 · 23 6 · 24 7 · 25 8 · 26 9 · 27 ፣ · 28 ፤ · 29 « · 31 » · 32 ? · 34 ሀ · 35 ሁ · 37 ሃ · 38 ሄ · 39 ህ · 40 ሆ · 41 ለ · 42 ሉ · 43 ሊ · 44 ላ · 45 ሌ · 46 ል · 47 ሎ · 48 መ · 49 ሙ · 50 ሚ · 51 ማ · 52 ሜ · 53 ም · 54 ሞ · 55 ረ · 56 ሩ · 57 ሪ · 58 ራ · 65 ር · 66 ሮ · 67 ሰ · 68 ሱ · 69 ሲ · 70 ሳ · 71 ሴ · 72 ስ · 73 ሶ · 74 ሸ · 75 ሹ · 77 ሻ · 79 ሽ · 80 ሾ · 81 ቀ · 82 ቁ · 83 ቂ · 84 ቃ · 85 ቄ · 86 ቅ · 87 ቆ · 88 በ · 89 ቡ · 90 ቢ · 95 ባ · 96 ቤ · 97 ብ · 98 ቦ · 99 ተ · 100 ቱ · 101 ቲ · 102 ታ · 103 ቴ · 104 ት · 105 ቶ · 106 ቸ · 107 ቹ · 109 ቻ · 110 ቼ · 111 ች · 113 ነ · 114 ኑ · 115 ኒ · 116 ና · 117 ኔ · 118 ን · 119 ኖ · 120 ኘ · 121 ኙ · 123 ኛ · 125 ኝ · 127 አ · 129 ኢ · 131 ኤ · 132 እ · 133 ኦ · 134 ከ · 135 ኩ · 137 ካ · 139 ክ · 140 ኮ · 141 ወ · 142 ዉ · 143 ዊ · 144 ዋ · 146 ው · 147 ዎ · 148 ዘ · 149 ዙ · 150 ዚ · 151 ዛ · 152 ዜ · 153 ዝ · 154 ዞ · 155 የ · 156 ዩ · 158 ያ · 159 ዬ · 160 ይ · 161 ዮ · 162 ደ · 163 ዱ · 164 ዲ · 165 ዳ · 166 ዴ · 167 ድ · 168 ዶ · 169 ጀ · 170 ጁ · 171 ጂ · 172 ጃ · 174 ጅ · 175 ጆ · 176 ገ · 177 ጉ · 178 ጊ · 179 ጋ · 180 ጌ · 181 ግ · 182 ጎ · 183 ጠ · 184 ጡ · 185 ጢ · 186 ጣ · 188 ጥ · 189 ጦ · 190 ጨ · 193 ጫ · 195 ጭ · 197 ጸ · 198 ጹ · 200 ጻ · 202 ጽ · 203 ጾ · 204 ፈ · 205 ፉ · 206 ፊ · 207 ፋ · 209 ፍ · 210 ፎ

`WashraxSecondary`:

17 ሐ · 20 ሓ · 21 ሔ · 22 ሕ · 34 ሠ · 35 ሡ · 37 ሣ · 39 ሥ · 55 ኀ · 58 ኃ · 62 ሏ · 76 ጧ · 82 ዐ · 85 ዓ · 87 ዕ · 94 ኽ · 113 ኳ · 115 ጐ · 118 ጓ · 133 ኋ · 135 ፀ · 145 ጳ · 146 ጴ · 147 ጵ
