# Gala Matching

A Python tool that pairs gala attendees from RSVP form responses using a weighted compatibility score, then exports the matches for organizers.

## How it works

1. **Load and clean** the RSVP CSV (a bilingual English/Chinese form export). Duplicate sign-ups are removed by email, and invalid MBTI entries are ignored.
2. **Respect constraints.** Attendees who opted out, or who are bringing their own dance partner, are never matched.
3. **Score every eligible pair** (max 100 points):

   | Factor | Points |
   | --- | --- |
   | Shared hobbies (keyword overlap) | up to 40 |
   | Complementary MBTI E/I | up to 25 |
   | Club member + non-member mix | up to 20 |
   | Gender | up to 15 |

4. **Match in two passes.** Pairs scoring 30 or more are matched greedily from highest score down. Anyone left over goes through a fallback pass that picks their best available partner, so every eligible attendee is paired.
5. **Report.** The tool writes two CSVs and prints a summary: match rate, gender and membership breakdowns, and score stats.

## Usage

Requires Python 3 (standard library only).

```
python matching.py "WUCC Gala RSVP.csv"
```

Outputs:
- `matching_results.csv`: each pair, with both attendees' details and their compatibility score
- `unmatched.csv`: anyone not matched, with the reason

RSVP data and generated results are not included in this repo, to protect attendee privacy.
