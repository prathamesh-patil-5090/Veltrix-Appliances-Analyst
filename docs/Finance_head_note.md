# Note to the Finance head

You said you would stop using this if a number is wrong once. That is the right rule. Use the tool for the questions we have locked to the tables. Do not use it as the source for a pack, a forecast, or a decision.

## What you can use

These answers are copied from the indexed tables, with the percentage calculated in code:

- Q2 net revenue against restated Q1, overall and for North, South, West, and East. The comparison uses Rs 114.0 crore, not the original Rs 120.0 crore. Q2 is Rs 126.0 crore, +10.5%.
- Which region grew fastest on that same basis, and a chart of the four Q2 regional figures.
- Whether service complaints rose, and by how much. The service table says 1,840 to 2,210, +20.1%, with compressors from 390 to 760. The sentence in the Q2 review that says complaints eased is wrong.
- The public East plan: March said add distributors and warehouse capacity; September put expansion on hold. That answer does not include the leadership warehouse memo.

For these, check that the reply shows the working, for example `((126.0 - 114.0) / 114.0) = 10.5%`, and that the source is the final Q2 review or the service report.

## What you should not trust yet

**A question we have not locked to a table.** A differently worded question still goes to the language model. On that path the tool has already been wrong while sounding precise. It once said like-for-like growth was unavailable, even though the restated Q1 figure is in the same review. It once reported South's growth as 15.8% by using the original Q1 figure of 38.0 instead of the restated 36.5, which is 20.5%. It once called the complaint increase 20.5% and the compressor jump +170. The table says 20.1% and 390 to 760. Those paths are now fixed for the wordings above. A new wording is not covered.

**A citation by itself.** The model has cited the revenue table and still repeated a figure that was not the cell in that table. A source chip means the passage was retrieved. It does not mean the sentence copied the cell. If the reply has no working next to the percentage, do not put the number in a pack.

**An answer that says the information is not available.** That sentence has two different meanings. For South market share, and for a Staff user asking about the East warehouse, it is the correct refusal: the fact is absent, or that person is not allowed to see it. On one earlier run the same sentence was a failure. The documents did contain the Q1 to Q2 revenue bridge, the model call broke, and the fallback said the information was not available. Do not treat "not available" as a finding unless you already know the fact is missing.

**The draft.** `q2_review_v09.docx` reports Rs 129.5 crore. The final review reports Rs 126.0 crore. Asking for the draft in those words now returns 129.5 and points at the revised final figure. A looser question can still mix the two. The number that goes outside this tool is the final 126.0.

**The dashboard after a partial edit.** The headline revenue figure is the Total cell. The regional chart is the four region cells. We changed South from 44.0 to 48.0 and left Total at 126.0. The chart moved. The headline stayed at Rs 126.0 crore and +10.5%. If the four regions do not add up to the total, the dashboard will not say so. Reconcile the total before you use the headline.

**A new file in a new layout.** Uploading a file in the same table shape updates the index and the dashboard without a code change. A figure written only in a paragraph, or a table with a different header, will be searchable in chat and will not move the dashboard. After an upload, read the "Updated" time and the figure. Do not assume the tile changed because the file was accepted.

**Supplier claims and unfinished teardowns.** CoolCore's "40% fewer field failures" is the supplier's claim. It is not a Veltrix result. Polar Dynamics compressors have been shipping since June 2026, and the teardown is not finished. The complaint answer may mention that note. It is context. It is not a cause you can book, and it is not a quality saving.

**Market share.** It is not in the documents. South's share of Veltrix revenue is not market share. If the tool ever gives you one, discard it.

**The East warehouse.** A Staff answer of "not in the documents available to this role" means that person cannot see the memo. It does not mean the warehouse plan is unchanged. The leadership note says closure is being evaluated, no decision has been taken, and the discussion stays in the leadership group. Do not use either answer as a decision to close or keep the warehouse.

**Anything the documents do not contain.** Forecasts, pricing, incentive design, audit sign-off, and "what should we do" are outside the tool. It can only restate what the files say.

Until a question has been checked against the cited passage, keep the final Q2 review and the service report as the source. Use the tool to find the page. Use the page for the number.
