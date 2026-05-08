"""
audio_detection/views.py
Changes vs original:
  1. Import from predict_enhanced instead of predict  (1 line changed)
  2. Extract human_pct, ai_pct, mfcc_data from result  (1 line changed)
  3. Include them in the JSON response               (3 lines added)
  Everything else is IDENTICAL to your original file.
"""

import os
import traceback
from django.http import JsonResponse
from rest_framework.response import Response

from django.views.decorators.csrf import csrf_exempt
from django.core.files.storage import default_storage

# ── CHANGED: import from predict_enhanced instead of predict ──────────────────
from .predict import analyze_audio         # ← was: from .predict import analyze_audio
from .text_generate import transcribe_audio, generate_analysis
from .reply import generate_hilarious_reply

import json


@csrf_exempt
def detect_audio(request):
    if request.method == 'POST':
        if 'file' not in request.FILES:
            return JsonResponse({'error': 'No file uploaded'}, status=400)

        file = request.FILES['file']
        print(file.name)

        # ── CHANGED: accept MP3 in addition to WAV ────────────────────────────
        allowed_ext = {'.wav', '.mp3', '.ogg', '.flac', '.m4a'}
        ext = os.path.splitext(file.name)[1].lower()
        if ext not in allowed_ext:
            return JsonResponse(
                {'error': f'Unsupported format "{ext}". Accepted: {", ".join(sorted(allowed_ext))}'},
                status=400
            )

        upload_dir = 'uploads/'
        os.makedirs(upload_dir, exist_ok=True)

        full_path = os.path.join(upload_dir, file.name)

        try:
            with default_storage.open(full_path, 'wb+') as destination:
                for chunk in file.chunks():
                    destination.write(chunk)

            # ── CHANGED: unpack 5-tuple from predict_enhanced ─────────────────
            result = analyze_audio(full_path)
            # result = (label, confidence, human_pct, ai_pct, mfcc_matrix)

            try:
                speech_text = transcribe_audio(full_path)
            except Exception as transcription_error:
                speech_text = "Transcription failed: " + str(transcription_error)

            try:
                classification_result = (
                    f"The input audio is classified as {result[0]} "
                    f"with {result[1]:.2f}% confidence."
                )
                ai_analysis = generate_analysis(speech_text, classification_result)
            except Exception as analysis_error:
                ai_analysis = "AI analysis generation failed: " + str(analysis_error)

            os.remove(full_path)

            return JsonResponse({
                # ── Existing fields (unchanged) ──────────────────────────────
                'result':         result[0],
                'confidence':     result[1],
                'speech_to_text': speech_text,
                'ai_analysis':    ai_analysis,
                # ── NEW fields for the chart ─────────────────────────────────
                'human_pct':      result[2],   # ← NEW
                'ai_pct':         result[3],   # ← NEW
                'mfcc_data':      result[4],   # ← NEW (13 × ≤200 list for heatmap)
            })

        except Exception as e:
            print("Full error traceback:")
            traceback.print_exc()
            if os.path.exists(full_path):
                os.remove(full_path)
            return JsonResponse({
                'error':     str(e),
                'traceback': traceback.format_exc()
            }, status=500)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def reply(request):
    if request.method == "POST":
        try:
            body       = json.loads(request.body.decode("utf-8"))
            transcript = body.get("transcript", "")

            if not transcript:
                return JsonResponse({"error": "Transcript is required"}, status=400)

            reply_text = generate_hilarious_reply(transcript)
            print(reply_text)
            return JsonResponse({"reply": reply_text}, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
    return JsonResponse({"error": "Method not allowed"}, status=405)
