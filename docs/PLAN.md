# Plan

Building closes at **12 AM on 30 Dec**, so 29 Dec is the last full day. Judges' review is 90% of the score: does it work, Sarvam depth, usefulness, originality, polish. The leaderboard is 10%.

**The one thing to be remembered for:** press one button and the same line goes from flat to felt, without losing your place.

| Phase | Day | Finished when |
| --- | --- | --- |
| 1. Working app | 25 Dec | Upload, dub, compare and edit work in practice mode. Checkpoint 1 is in. |
| 2. Real voices | 26 Dec | Your own 20-second clip is dubbed into Hindi and sounds right. |
| 3. Accuracy and languages | 27 Dec | Feelings are measured on 40 lines. 10 Indian languages are checked. |
| 4. Public link and film | 28 Dec | A stranger can use the link on a phone. The demo film is recorded. |
| 5. Submit | 29 Dec | Submitted by 9 PM, three hours early. |

## Phase 1: working app (25 Dec)

- [x] Pipeline: listen, decide the feeling, write the script, perform, match timing
- [x] Studio: original, flat and felt takes in sync, with an editable script
- [x] Automated tests, including a real browser run
- [ ] Submit [Checkpoint 1](checkpoints/01-blueprint.md)
- [ ] Put the key in `.env` and run `python scripts/check_live.py`
- [ ] Send a leaderboard update with this repo's link

## Phase 2: real voices (26 Dec)

- [ ] Record the demo clip in [DEMO.md](DEMO.md) and dub it into Hindi
- [ ] Listen to all 7 voices on the same four lines and keep the best 4
- [ ] Record two or three takes of a line and let people pick one
- [x] Hear feelings in the voice itself, after the first real clip got 1 of 5 right
- [ ] Fix what else the real clip breaks: line splits, timing, volume between lines
- [ ] Add a "Watch an example" button that opens a finished dub instantly and costs no credits

## Phase 3: accuracy and languages (27 Dec)

- [ ] Build a test set: 40 short lines, 5 per feeling, recorded by at least 3 people who agree to it
- [ ] Compare **words only**, **voice only** and **both**, and publish both numbers, whatever they show
- [ ] Set the "check this one" threshold from those results, not by guesswork
- [ ] Play each of the 10 languages to someone who speaks it. List any that weren't checked.
- [ ] Transcribe each dub again with Saaras to catch dropped words

## Phase 4: public link and film (28 Dec)

- [ ] Deploy the Docker image with the key as a server secret
- [ ] Attack the live app: uploads, other people's files, limits, script injection, exposed secrets. Fix and repeat.
- [ ] Test on a real Android phone, an iPhone and a slow connection
- [ ] Check with a keyboard only and with a screen reader
- [ ] Ask 5 people to use it without help. Fix the first place each one stops.
- [ ] Record the film in [DEMO.md](DEMO.md)

## Phase 5: submit (29 Dec)

- [ ] Morning: fixes only, no new features
- [ ] README has the live link, film, results and known limits
- [ ] Fill in the team form and the final form shared on Discord
- [ ] Fill in the product feedback form (10 points)
- [ ] Submit by 9 PM, then open every link in a private window

## Every day

- Commit to this repo. Each day is worth 5 points, and all five add 15 more.
- Post one honest clip or lesson, tag @SarvamAI and @SarvamForDevs, and add it to the leaderboard form. Up to 5 posts a day count.
- Do the day's checkpoint.
- Call the voice "Sarvam's latest TTS model" in public. Its name and docs link stay out of this repo, posts and the film. A test checks the repo.

## Risks

| Risk | What we do |
| --- | --- |
| A feeling is misread | Show how sure it is, and let people change it in one click |
| A performance misses the feeling | Record more takes and keep the best |
| The dub is longer than the original | Ask for shorter lines, speed up by at most 1.3x, then flag it |
| Credits run out | Hourly and daily limits, and the example costs nothing |
| The API is slow while judging | The example is already made |
| Early access ends with the hackathon | The film and the example keep working |

## Left out on purpose

Voice cloning, lip sync, several speakers, clips over 30 seconds, accounts. Each one would take a day away from making the main moment excellent.
