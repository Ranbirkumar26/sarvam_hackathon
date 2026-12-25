# Demo film

A 100-second explainer. Every voice was made by the app itself with Sarvam text to speech. The 3D voice bars move to the real recordings.

```bash
pip install scipy playwright && npm install --prefix film
cd film && python audio.py && cd ..          # voices + music -> mix.wav, env.json
python -m http.server 8200 &                 # from the repo root
cd film && python shoot.py sheet look.jpg 6 50 88    # check a few moments
python shoot.py seg 0 3045 film.mp4 && ffmpeg -i film.mp4 -i mix.wav -c:v copy -c:a aac dublok.mp4
```
