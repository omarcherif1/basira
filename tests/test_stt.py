"""Reconnaissance vocale sur les phrases en derja enregistrées par l'équipe.

    cd backend && .venv/Scripts/python -X utf8 ../tests/test_stt.py

Enregistrements dans tests/voice/ (jamais commités) : un fichier audio par phrase (m4a, wav, mp3…),
et tests/voice/phrases.txt avec une ligne par fichier : `nom_du_fichier | phrase attendue`.

Compare trois réglages de Whisper : sans prompt, prompt = liste de mots en arabizi (VOCABULARY),
prompt = la même liste en lettres arabes. Vérifie aussi que le silence et le bruit ne donnent rien.
La décision « bien comprise » se fait en lisant : la question transcrite permet-elle de bien répondre ?
"""
import difflib
import io
import pathlib
import re
import sys
import time
import wave

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))

from app import stt  # noqa: E402

VOICE = pathlib.Path(__file__).parent / "voice"
PAUSE_S = 3.5  # quota Whisper gratuit : 20 requêtes par minute
ARABIC_VOCABULARY = "فمّا، برشا، قدّامي، وصفلي، شنوّة، وين، فلوس، دينار، كرسي، باب، عاود، زيد، كمّلت، بلاصة، لافتة، اقرا"
VARIANTS = {"sans prompt": None, "prompt arabizi": stt.VOCABULARY, "prompt arabe": ARABIC_VOCABULARY}


def normalize(text: str) -> str:
    text = re.sub(r"[ً-ْـ]", "", text.lower())  # voyelles courtes, chadda, tatwil
    text = text.translate(str.maketrans("أإآةى", "اااهي"))
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def similarity(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, normalize(a), normalize(b)).ratio()


def wav(samples: np.ndarray) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(samples.astype(np.int16).tobytes())
    return buf.getvalue()


def main():
    expected = {}
    if (VOICE / "phrases.txt").exists():
        for line in (VOICE / "phrases.txt").read_text(encoding="utf-8").splitlines():
            if "|" in line:
                name, phrase = line.split("|", 1)
                expected[name.strip()] = phrase.strip()
    files = sorted(p for p in VOICE.glob("*") if p.suffix.lower() in {".m4a", ".wav", ".mp3", ".ogg", ".aac", ".webm"})
    if not files:
        sys.exit(f"Aucun enregistrement dans {VOICE} (voir l'en-tête de ce script).")

    rng = np.random.default_rng(0)
    checks = {"silence 2 s": wav(np.zeros(32000)), "bruit 2 s": wav(rng.normal(0, 1500, 32000)),
              "fichier vide": b""}
    print("Silence et bruit (attendu : rien, donc « répète ») :")
    for name, audio in checks.items():
        for variant, prompt in VARIANTS.items():
            text = stt.transcribe(audio, "test.wav", prompt=prompt)
            print(f"  {name:12} {variant:15} -> {'rien (OK)' if not text else '« ' + text + ' » (KO)'}")
            if audio:
                time.sleep(PAUSE_S)

    timings = {v: [] for v in VARIANTS}
    scores = {v: [] for v in VARIANTS}
    for path in files:
        audio = path.read_bytes()
        target = expected.get(path.name, "")
        print(f"\n{path.name} ({len(audio) // 1024} Ko)  attendu : « {target or '?'} »")
        for variant, prompt in VARIANTS.items():
            t = time.perf_counter()
            text = stt.transcribe(audio, path.name, prompt=prompt)
            ms = round((time.perf_counter() - t) * 1000)
            timings[variant].append(ms)
            score = similarity(text, target) if target else None
            if score is not None:
                scores[variant].append(score)
            print(f"  {variant:15} {ms:5} ms  « {text} »" + (f"  ressemblance {score:.0%}" if score is not None else ""))
            time.sleep(PAUSE_S)

    print("\nRésumé (la ressemblance est indicative : arabizi et lettres arabes ne se comparent pas)")
    for variant in VARIANTS:
        mean = f"{np.mean(scores[variant]):.0%}" if scores[variant] else "-"
        print(f"  {variant:15} médiane {int(np.median(timings[variant]))} ms, ressemblance moyenne {mean}")


if __name__ == "__main__":
    main()
