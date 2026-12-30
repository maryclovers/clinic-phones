# Clinic Phone Line Requirements

**The clinic wants an app. I said move one person first.**

Patients ring to change an appointment and nobody picks up. The manager has seen another clinic's app and wants one. Before anybody buys anything, somebody has to go and find out what is really going on, and that is the job I did here.

**[Read the pack](pack.pdf)**. It has how the clinic works today, how it should work, who wants what, 12 user stories with 30 tests, the risks and a 12 week plan.

The clinic is made up, and so is everybody in it.

## What I found

I built the phone line in code, one call at a time, and played 200 weeks through each option.

| | Calls answered | On Monday before 10 |
|---|---|---|
| Leave it alone | 60% | 35% |
| Let people change an appointment by text | 67% | 42% |
| Put one more person on the phones from 8:30 to 11 | 72% | 53% |
| Both | 80% | 65% |

So the rota beats the technology, and it costs nothing to buy. About a quarter of the calls are the same people ringing back because nobody answered the first time. Get to the morning ones and a lot of the later ones never happen.

I made up the numbers that go in, so this does not prove anything about a real clinic. The one that matters most is how many people would reply to a text. I guessed 40%. At 60% the texts are about as good as the extra person, and at 10% they do nearly nothing. That is why the plan tries one clinic before it buys for all of them.

## The part I would want to talk about

The manager wants every clinic in. The consultant wants the urgent ones left out. I could not give them both what they want, so I asked what happens if each of them is wrong. If the manager is wrong, somebody with a lump waits another month. If the consultant is wrong, a few people have to ring. The consultant gets her way.

And story 8 is the one I care about most. If you give people a number to text, one night somebody is going to text it that they have chest pain. Nobody in the meeting asked for that one.

## What is missing

Nobody has built this, so none of the 30 tests have been run. No real receptionist has read it either, and she would find something in 5 minutes. There is no price for the texts because I do not have one.

## The files

- [pack.pdf](pack.pdf), the whole thing in 7 pages
- [test_sheet.xlsx](test_sheet.xlsx), the 30 tests ready for reception to fill in
- [calls.csv](calls.csv), one made-up week on the phones
- `stories.json`, the stories. The pack and the test sheet are both built from it, so they cannot disagree
- `phones.py`, the phone line

```bash
pip install -r requirements.txt
python phones.py      # plays the weeks
python pack.py        # builds the PDF and the test sheet, needs Google Chrome
python -m pytest
```

Written by Clovers Akitoye.
