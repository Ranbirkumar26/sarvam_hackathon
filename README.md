# DubLok Emotion

Dub a short clip into Indian languages and keep how each line was said. A whisper stays a whisper.

Made for the Sarvam Year-End Hackathon, 25 to 30 December 2026. Follow the [plan](docs/PLAN.md) and the [demo script](docs/DEMO.md).

![First sketch of the main screen](docs/checkpoints/01-sketch.png)

## How it works

1. **Saaras** writes down the words, with a time for each one.
2. The app measures the delivery of every line: loudness, pitch, pace and breathiness.
3. **Sarvam Prism** weighs the words and the delivery, and gives a probability for each of 8 feelings.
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

## Limits

- Clips up to 30 seconds, with one speaker.
- The new voice replaces the whole soundtrack, including music.
- Feelings can be misread, so each line shows how sure the app is. Accuracy hasn't been measured yet.
- Uploads are deleted after 6 hours, the next time someone uploads a clip.
