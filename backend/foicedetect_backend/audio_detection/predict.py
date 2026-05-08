"""
predict_enhanced.py  –  FoiceDetect
====================================
Drop this file into your audio_detection/ folder.
Rename (or replace) the existing predict.py with this one.

Changes vs original predict.py:
  • Accepts MP3, WAV, and other formats (not just .wav)
  • Uses the same richer features as train_voices.py
  • Returns (result, confidence, human_pct, ai_pct, mfcc_matrix)
    – first two elements are identical to the original, so existing
      views.py code that only reads result[0] and result[1] still works
      with zero modification.

To enable the chart in views.py, add two lines (see views.py patch below).
"""

import os
import librosa
import numpy as np
import joblib

# ── Match training configuration ───────────────────────────────────────────────
N_MFCC    = 40
SR_TARGET = 16000
SEG_SEC   = 30          # analyse the first 30 seconds (same as training)


def _extract_features(audio_path: str):
    """
    Extract the same 206-dim feature vector used during training.
    Returns (feature_vector, mfcc_matrix_for_viz) or (None, None) on error.
    """
    try:
        y, sr = librosa.load(audio_path, sr=SR_TARGET, mono=True, duration=SEG_SEC)
    except Exception as exc:
        print(f"[predict] load error: {exc}")
        return None, None

    if len(y) < sr:
        print("[predict] audio too short (<1 s)")
        return None, None

    hop = 512
    fft = 2048

    mfcc      = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=N_MFCC, n_fft=fft, hop_length=hop)
    d_mfcc    = librosa.feature.delta(mfcc)
    contrast  = librosa.feature.spectral_contrast(y=y, sr=sr, n_fft=fft, hop_length=hop)
    chroma    = librosa.feature.chroma_stft(y=y, sr=sr, n_fft=fft, hop_length=hop)
    centroid  = librosa.feature.spectral_centroid(y=y, sr=sr, n_fft=fft, hop_length=hop)
    flatness  = librosa.feature.spectral_flatness(y=y, n_fft=fft, hop_length=hop)
    zcr       = librosa.feature.zero_crossing_rate(y, hop_length=hop)
    rms       = librosa.feature.rms(y=y, hop_length=hop)

    def ms(feat):
        return np.concatenate([np.mean(feat, axis=1), np.std(feat, axis=1)])

    feat_vec = np.concatenate([
        ms(mfcc), ms(d_mfcc), ms(contrast), ms(chroma),
        ms(centroid), ms(zcr), ms(rms), ms(flatness),
    ])

    # ── MFCC matrix for the frontend heatmap visualisation ──────────────────
    # Downsample time axis to max 200 frames so JSON stays small
    mfcc_13 = mfcc[:13]                     # first 13 coefficients for display
    if mfcc_13.shape[1] > 200:
        idx = np.linspace(0, mfcc_13.shape[1] - 1, 200, dtype=int)
        mfcc_13 = mfcc_13[:, idx]

    return feat_vec, mfcc_13.tolist()


def analyze_audio(input_audio_path: str):
    """
    Analyse an audio file and return classification results.

    Returns
    -------
    tuple  (result, confidence, human_pct, ai_pct, mfcc_matrix)
        result      : "Genuine" | "Deepfake" | "Error"
        confidence  : float 0-100  (confidence in the predicted class)
        human_pct   : float 0-100  (probability of being a human voice)
        ai_pct      : float 0-100  (probability of being AI/synthetic)
        mfcc_matrix : list[list[float]]  (13 × ≤200 frames) for heatmap

    The first two elements are identical to the original predict.py return
    value, so existing code that reads result[0] / result[1] is unaffected.
    """
    MODEL_FILE  = "svm_model.pkl"
    SCALER_FILE = "scaler.pkl"

    error_return = ("Error", 0.0, 0.0, 0.0, [])

    # ── Validate path ────────────────────────────────────────────────────────
    if not os.path.exists(input_audio_path):
        print(f"[predict] file not found: {input_audio_path}")
        return error_return

    ext = os.path.splitext(input_audio_path)[1].lower()
    supported = {".wav", ".mp3", ".ogg", ".flac", ".m4a"}
    if ext not in supported:
        print(f"[predict] unsupported format: {ext}")
        return error_return

    # ── Load model ───────────────────────────────────────────────────────────
    if not os.path.exists(MODEL_FILE) or not os.path.exists(SCALER_FILE):
        print("[predict] model not found — run train_voices.py first")
        return error_return

    try:
        clf    = joblib.load(MODEL_FILE)
        scaler = joblib.load(SCALER_FILE)
    except Exception as exc:
        print(f"[predict] model load error: {exc}")
        return error_return

    # ── Extract features ─────────────────────────────────────────────────────
    feat, mfcc_matrix = _extract_features(input_audio_path)
    if feat is None:
        return error_return

    # ── Predict ──────────────────────────────────────────────────────────────
    try:
        feat_scaled = scaler.transform(feat.reshape(1, -1))
        probs       = clf.predict_proba(feat_scaled)[0]   # [P(human), P(ai)]
        pred_label  = clf.predict(feat_scaled)[0]          # 0=human, 1=AI

        human_pct = round(float(probs[0]) * 100, 2)
        ai_pct    = round(float(probs[1]) * 100, 2)

        if pred_label == 0:
            result     = "Genuine"
            confidence = human_pct
        else:
            result     = "Deepfake"
            confidence = ai_pct

        print(f"[predict] {result} — human: {human_pct:.1f}%  AI: {ai_pct:.1f}%")
        return (result, confidence, human_pct, ai_pct, mfcc_matrix)

    except Exception as exc:
        print(f"[predict] inference error: {exc}")
        return error_return
