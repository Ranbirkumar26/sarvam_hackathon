# DubLok Emotion

Dub a short clip into Indian languages and keep how each line was said. A whisper stays a whisper.

Made for the Sarvam Year-End Hackathon, 25 to 30 December 2026. Follow the [plan](docs/PLAN.md) and the [demo script](docs/DEMO.md).

![First sketch of the main screen](docs/checkpoints/01-sketch.png)

## How it works

1. **Saaras** writes down the words, with a time for each one.
2. A small listening model hears the feeling in the voice itself: pitch, loudness, pace and tone, compared with the speaker's other lines. It runs inside the app.
3. **Sarvam Prism** gives a probability for each feeling from the words alone. The two are combined, and neutral words never cancel a feeling that was heard. Whispering is detected separately, so a quiet sad line isn't whispered and a loud scared one isn't shouted.
4. **Sarvam 105B** rewrites the script so it can be spoken naturally in the time available. Every line is checked, and **Mayura** translates any that come back in the wrong language.
5. **Bulbul**, Sarvam's text to speech, performs each line.
6. The app places every line at its original time and puts the voice back on the picture.

You can then switch between the original, a flat dub and the felt dub while it plays, and change any line. Only that line is recorded again.

The type performs too: whispers are thin and narrow, shouts are wide and heavy. It's set in [Anek](https://github.com/EkType/Anek), an Indian typeface that covers every script here.

## Run it

You need Python 3.10 or later and ffmpeg (`brew install ffmpeg` on a Mac).

```bash
git clone https://github.com/Ranbirkumar26/sarvam_hackathon
cd sarvam_hackathon
./start.sh
```

Open http://localhost:8000. Without a key it runs in **practice mode**, with sample words and placeholder tones. For real dubs, put your key in `.env` and start it again:

| Setting | What it is |
| --- | --- |
| `SARVAM_API_KEY` | Create one at [indus.sarvam.ai/key-management](https://indus.sarvam.ai/key-management) |
| `SARVAM_TTS_MODEL` | The text to speech model |
| `SARVAM_TTS_EXPRESSIVE` | `1` if that model understands feeling tags. Otherwise both dubs sound the same. |

Check your key against every Sarvam API it uses with `.venv/bin/python scripts/check_live.py`.

## Test it

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The tests never use your key. They cover timing, delivery measurement, the Sarvam request formats, bad uploads, private files and limits, plus a full run in Chrome.

## How well it hears feelings

Tested on 19 actors the listening model was never trained on, in clips of 5 lines, from the voice alone:

| | Right |
| --- | --- |
| Guessing between 5 feelings | 20% |
| One human listener, voice only | about 47% |
| The app's listening model | 59% |
| The same, with a different simulated microphone per actor | 54% |
| The same, when it is at least 60% sure (44% of lines) | 72% |

It is best at anger (70%) and weakest at fear (34%), which it often takes for sadness. The human figure comes from the dataset's own ratings, leaving out votes for disgust, which this app doesn't use.

These are American actors reading 12 fixed sentences, so expect lower numbers on everyday Indian speech. On synthetic voices it still leans towards anger. That's why the app shows how sure it is, reads a line plainly when it isn't sure, and lets you change any feeling.

The model is trained on [CREMA-D](https://github.com/CheyneyComputerScience/CREMA-D) (Cao et al., 2014), used under the Open Database License. `scripts/train_listener.py` repeats the training and the test.

## Limits

- Clips up to 30 seconds, with one speaker.
- The new voice replaces the whole soundtrack, including music.
- Feelings can be misread, so each line shows how sure the app is.
- Uploads are deleted after 6 hours, the next time someone uploads a clip.
