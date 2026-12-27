# AI judgment

I used Claude throughout this project. It wrote much of the code. I set the duplicate and refund rules and made the final business decision.

## Who did what

| Part | Me | Claude |
| --- | --- | --- |
| Cleaning | Set the duplicate and refund rules, completed the city, duplicate, test-order, night, launch and delivered-order logic | Suggested checks, wrote the script template, reviewed my logic |
| 12 questions | Drafted Q2 to Q5 | Corrected Q2 to Q5, wrote Q1 and Q6 to Q12 |
| Experiment | First chose orders as the success metric | Wrote the analysis and argued for margin instead |
| Dashboard | Ran and deployed it | Wrote the code |
| Memo and report | Made the decision, wrote the first memo draft | Suggested the options, edited the memo, drafted this report |
| README and bonus | Reviewed them | Wrote both |

## How the work was checked

- I ran the scripts on my own computer and checked their output.
- Claude calculated the answers a second time in pandas, separately from the SQL, and compared the two.
- The cleaning script checks for missing cities, repeated IDs and lost refunds.
- I checked the margin of one order by hand to see if everything was going right.

## Where AI was wrong

**The most important mistake was the break-even target.** Claude first said each store needed about 47 orders a night. That used today’s mix, where about half the users pay no fee, but my decision was to charge everyone. The right figure is about 37. The mistake came out when we estimated each city’s result with the fee charged. With 47 as the target, Bengaluru would have looked like a failure when it is likely to be profitable.

| Other AI mistakes | How it was found |
| --- | --- |
| Gave net revenue as GMV − discounts − refunds | The cost sheet says 22% of (GMV − discount) + delivery fee |
| Warned that refunds shared the order’s ID | In the data, refund IDs end in `-R` |
| Missed a hidden space in city names, leaving 20,384 cleaned rows with no city | The “Missing city” check was not zero, so `trim()` was added |
| First dashboard version crashed on a column named `repeat` | Testing before use |

## Where AI corrected me

- My first duplicate rule was “same order ID **or** same time”. That would have deleted real orders placed in the same second.
- My first queries for Q2 to Q5 left out the launch date filter.
- My memo draft compared today’s order counts with the target for paid delivery.