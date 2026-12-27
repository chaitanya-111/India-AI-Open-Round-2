# Zippto Night Owl: are late-night orders making or losing money?

India AI Open, Round 2, Data Analyst (Build).

**Answer:** yes, nights lose money: ₹21.52 per order since launch. The cause is low volume. I recommend ending free delivery, keeping nights in Bengaluru, giving Mumbai 4 weeks to prove itself, and stopping nights in Gurugram and Hyderabad.

- [Live dashboard](https://india-ai-open-round-2-9jlgpegnsofak4urbxjwyz.streamlit.app/)
- [Full report, with the one-page CFO memo](report.pdf)
- [AI log: who did what, and where AI was wrong](ai_log.md)

## Main findings

| | Night | Day |
| --- | --- | --- |
| Delivered orders since launch | 29,343 | 144,383 |
| Average order value | ₹475.08 | ₹575.30 |
| Contribution margin per order | −₹21.52 | ₹97.17 |
| On-time | 80.31% | 66.58% |

- **Free delivery** raised night orders by 14.9% but cut night margin by ₹12.48 per user. The lift faded to zero by week 8.
- **Break-even** is about 37 orders per store per night if everyone pays the fee. The estimates are 42.6 for Bengaluru, 36.7 for Mumbai, and about 21 for Gurugram and Hyderabad.
- **Habit:** night users do not order more during the day.

The cost sheet has no daytime store cost, so the day margin looks better than it really is.

## How to run it

Use Python 3.12 or later, from the main folder of this repo:

```
python -m pip install -r requirements.txt duckdb numpy
```

Run the scripts in this order, because each one uses tables made by the ones before it:

| Order | Script | What it does |
| --- | --- | --- |
| 1 | `profile_orders.py` | Loads the raw orders and looks for problems |
| 2 | `check_duplicates.py` | Tests the duplicate rule |
| 3 | `check_refunds.py` | Converts times to IST and compares refunds with their orders |
| 4 | `clean_orders.py` | Builds the clean tables and runs checks |
| 5 | `answers.py` | Answers the 12 questions and builds the margin tables |
| 6 | `experiment.py` | Free delivery against control, with confidence intervals |
| 7 | `scenario.py` | Each city's result if everyone pays the fee |
| 8 | `bonus.py` | Daytime orders by night users, and a 4-week night forecast |
| 9 | `export_dashboard.py` | Writes the files the dashboard reads |

Then start the dashboard:

```
python -m streamlit run app.py
```

## Definitions

- **Night:** orders placed from 00:00 up to, but not including, 04:00 IST.
- **Since launch:** orders placed on or after 28 September 2026, 00:00 IST.
- **Net revenue:** 22% of (GMV − discount) + delivery fee, from the cost sheet.
- **Contribution margin:** net revenue − rider cost for that hour − ₹7 packaging − night store cost.
- **Night store cost:** ₹2,300 per night-enabled store for every night since launch.

The raw data is in `data/`, unchanged from the organisers' dataset (v1.1).