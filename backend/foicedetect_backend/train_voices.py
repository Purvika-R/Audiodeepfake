"""
train_voices.py  –  FoiceDetect  |  Human vs AI Voice Trainer
==============================================================
Drop this file into your backend root (same folder as train.py).
Run once to produce svm_model.pkl and scaler.pkl.

Folder structure expected:
    real/   ← human voice files  (.mp3 or .wav)
    fake/   ← AI voice files     (.mp3 or .wav)

Requirements (already in your requirements.txt):
    librosa, scikit-learn, numpy, joblib

For MP3 support, librosa needs one of:
    pip install soundfile audioread          (usually enough)
    OR install ffmpeg  (brew install ffmpeg / apt install ffmpeg)
"""

import os
import glob
import librosa
import numpy as np
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import (
    accuracy_score, confusion_matrix, classification_report, roc_auc_score
)
from sklearn.calibration import CalibratedClassifierCV
import joblib

# ── Configuration ──────────────────────────────────────────────────────────────
N_MFCC        = 40        # richer than original 13
SR_TARGET     = 16000     # resample all audio to 16 kHz
SEGMENT_SEC   = 30        # use first 30 s (handles tracks of varying length)
MODEL_FILE    = "svm_model.pkl"
SCALER_FILE   = "scaler.pkl"
SUPPORTED_EXT = (".mp3", ".wav", ".ogg", ".flac", ".m4a")


def extract_features(audio_path: str) -> np.ndarray | None:
    """
    Extract a rich feature vector from an audio file.
    Works on MP3 and WAV (and most other formats librosa supports).

    Features (206 total):
      MFCC           mean+std  (40×2 = 80)
      Δ-MFCC         mean+std  (40×2 = 80)
      Spectral contrast mean+std (7×2 = 14)
      Chroma STFT    mean+std  (12×2 = 24)
      Spectral centroid mean+std (1×2 = 2)
      ZCR            mean+std  (1×2 = 2)
      RMS energy     mean+std  (1×2 = 2)
      Spectral flatness mean+std(1×2 = 2)
    """
    try:
        y, sr = librosa.load(audio_path, sr=SR_TARGET, mono=True,
                             duration=SEGMENT_SEC)
    except Exception as exc:
        print(f"  [SKIP] {os.path.basename(audio_path)}: {exc}")
        return None

    if len(y) < sr * 1:           # must be at least 1 second
        print(f"  [SKIP] {os.path.basename(audio_path)}: too short")
        return None

    hop  = 512
    fft  = 2048

    # MFCC + delta
    mfcc  = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=N_MFCC, n_fft=fft, hop_length=hop)
    d_mfcc = librosa.feature.delta(mfcc)

    # Spectral
    contrast = librosa.feature.spectral_contrast(y=y, sr=sr, n_fft=fft, hop_length=hop)
    chroma   = librosa.feature.chroma_stft(y=y, sr=sr, n_fft=fft, hop_length=hop)
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr, n_fft=fft, hop_length=hop)
    flatness = librosa.feature.spectral_flatness(y=y, n_fft=fft, hop_length=hop)

    # Time domain
    zcr = librosa.feature.zero_crossing_rate(y, hop_length=hop)
    rms = librosa.feature.rms(y=y, hop_length=hop)

    def ms(feat):          # mean + std across time axis → 2× features
        return np.concatenate([np.mean(feat, axis=1), np.std(feat, axis=1)])

    feat_vec = np.concatenate([
        ms(mfcc),
        ms(d_mfcc),
        ms(contrast),
        ms(chroma),
        ms(centroid),
        ms(zcr),
        ms(rms),
        ms(flatness),
    ])

    return feat_vec


def load_directory(directory: str, label: int):
    X, y = [], []
    directory = os.path.normpath(directory)

    files = []
    for ext in SUPPORTED_EXT:
        files += glob.glob(os.path.join(directory, f"*{ext}"))
        files += glob.glob(os.path.join(directory, f"*{ext.upper()}"))

    files = list(set(files))      # de-dup

    if not files:
        print(f"\n[WARNING] No audio files found in: {directory}")
        return None, None

    label_name = "Human" if label == 0 else "AI"
    print(f"\n[{label_name}] Loading {len(files)} file(s) from: {directory}")

    for path in sorted(files):
        feat = extract_features(path)
        if feat is not None:
            X.append(feat)
            y.append(label)
            print(f"  ✓ {os.path.basename(path)}")

    print(f"  → {len(X)} samples extracted")
    return X, y


def train_and_save(X: np.ndarray, y: np.ndarray):
    print(f"\n[TRAIN] Dataset: {len(X)} samples, {X.shape[1]} features each")
    print(f"        Human: {np.sum(y==0)}  |  AI: {np.sum(y==1)}")

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # --- Cross-validation (if enough samples) ---
    if len(X) >= 10:
        base_svm = SVC(kernel="rbf", C=10, gamma="scale",
                       probability=True, random_state=42, class_weight="balanced")
        cv_scores = cross_val_score(base_svm, X_scaled, y,
                                    cv=min(5, len(np.unique(y, return_counts=True)[1])),
                                    scoring="accuracy")
        print(f"\n[CV] {len(cv_scores)}-fold accuracy: "
              f"{cv_scores.mean()*100:.1f}% ± {cv_scores.std()*100:.1f}%")

    # --- Final model with Platt scaling for calibrated probabilities ---
    svm = SVC(kernel="rbf", C=10, gamma="scale",
              probability=True, random_state=42, class_weight="balanced")

    if len(X) >= 6:
        X_tr, X_te, y_tr, y_te = train_test_split(
            X_scaled, y, test_size=0.2, random_state=42, stratify=y
        )
        svm.fit(X_tr, y_tr)

        y_pred = svm.predict(X_te)
        y_prob = svm.predict_proba(X_te)[:, 1]

        print(f"\n[EVAL] Held-out accuracy : {accuracy_score(y_te, y_pred)*100:.1f}%")
        print(f"       ROC-AUC           : {roc_auc_score(y_te, y_prob):.3f}")
        print("\n[EVAL] Classification report:")
        print(classification_report(y_te, y_pred, target_names=["Human", "AI"]))
        print("[EVAL] Confusion matrix:")
        print(confusion_matrix(y_te, y_pred))
    else:
        print("[TRAIN] Small dataset — training on all samples.")
        svm.fit(X_scaled, y)

    joblib.dump(svm, MODEL_FILE)
    joblib.dump(scaler, SCALER_FILE)
    print(f"\n[SAVE] Model  → {MODEL_FILE}")
    print(f"[SAVE] Scaler → {SCALER_FILE}")
    print("\n✅ Training complete! Re-start your Django server to pick up the new model.")


def main():
    cwd      = os.getcwd()
    real_dir = os.path.join(cwd, "real")
    fake_dir = os.path.join(cwd, "fake")

    print("=" * 60)
    print("  FoiceDetect – Human vs AI Voice Trainer")
    print("=" * 60)
    print(f"  Human folder : {real_dir}")
    print(f"  AI folder    : {fake_dir}")

    X_real, y_real = load_directory(real_dir, label=0)
    X_fake, y_fake = load_directory(fake_dir, label=1)

    if X_real is None or X_fake is None or len(X_real) == 0 or len(X_fake) == 0:
        print("\n[ERROR] Both 'real/' and 'fake/' must contain audio files.")
        return

    if len(X_real) < 2 or len(X_fake) < 2:
        print("\n[WARN] Very few samples — model may not generalise well.")
        print("       Aim for at least 10+ files per class for useful accuracy.")

    X = np.vstack([X_real, X_fake])
    y = np.hstack([y_real, y_fake])

    train_and_save(X, y)


if __name__ == "__main__":
    main()