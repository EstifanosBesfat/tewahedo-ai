# Word matches beside the meaning search (design)

**Why:** «ኃጢአትን ለንስሐ አባት መናዘዝ ለምን አስፈለገ?» was refused, although የንስሐ ሕይወት answers it on PDF
page 74. The meaning search (BGE-M3) ranked that passage 82nd; matching three-letter pieces of
words ranked it 1st.

**Behavior:** Gemini gets the usual 3 passages and then up to 3 passages that share the most word
pieces with the question. Nothing is replaced. The Groq path and the evaluation baseline are unchanged.

**Measured** on 22 questions (4 I wrote about confession, 10 unreviewed drafts, 8 verified): a right
passage reached Gemini for 20 before and 21 after; none was lost. «ለንስሐ አባት መናዘዝ ምን ይጠቅማል?» still
misses (word rank 8).

**Rejected:** merging the two rankings. It lowered recall here, as in the October experiment.
