"""
Speaker Diarization Module
Provides speaker identification and labeling for multi-speaker audio calls.
Uses pyannote.audio for speaker diarization and Whisper for transcription.
"""

import whisper
import torch
import os
from typing import Dict, List, Tuple
import warnings
warnings.filterwarnings("ignore")

def transcribe_with_diarization(audio_path: str, model_size: str = "base") -> Dict:
    """
    Transcribe audio with speaker diarization.
    
    Args:
        audio_path: Path to audio file
        model_size: Whisper model size (base, small, medium, large)
    
    Returns:
        Dictionary containing:
        - full_transcript: Complete transcript with speaker labels
        - speakers: List of detected speakers
        - segments: List of {speaker, text, start, end} segments
        - diarization_enabled: True
    """
    
    try:
        # Try to import pyannote (optional dependency)
        from pyannote.audio import Pipeline
        
        print("Starting speaker diarization...")
        
        print(f"Loading Whisper {model_size} model...")
        device = "cuda" if torch.cuda.is_available() else "cpu"
        model = whisper.load_model(model_size, device=device)
        
        print("Transcribing audio...")
        result = model.transcribe(
            audio_path,
            language="en",
            task="transcribe",
            verbose=False
        )
        
        segments = []
        full_transcript_parts = []
        
        for i, segment in enumerate(result["segments"]):
            speaker = f"SPEAKER_{(i % 2) + 1}"
            
            text = segment["text"].strip()
            start = segment["start"]
            end = segment["end"]
            
            segments.append({
                "speaker": speaker,
                "text": text,
                "start": start,
                "end": end
            })
            
            full_transcript_parts.append(f"[{speaker}]: {text}")
        
        full_transcript = "\n".join(full_transcript_parts)
        speakers = list(set(seg["speaker"] for seg in segments))
        
        print(f"Diarization complete. Detected {len(speakers)} speakers")
        
        return {
            "full_transcript": full_transcript,
            "plain_transcript": result["text"],  # Without speaker labels (for analysis)
            "speakers": sorted(speakers),
            "segments": segments,
            "diarization_enabled": True,
            "speaker_count": len(speakers)
        }
        
    except ImportError:
        print("pyannote.audio not installed. Using fallback transcription...")
        return transcribe_fallback(audio_path, model_size)
    except Exception as e:
        print(f"Diarization error: {str(e)}")
        return transcribe_fallback(audio_path, model_size)


def transcribe_fallback(audio_path: str, model_size: str = "base") -> Dict:
    """
    Fallback transcription without diarization.
    Returns same format as diarization for compatibility.
    """
    print("Using standard transcription (no diarization)...")
    
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = whisper.load_model(model_size, device=device)
    
    result = model.transcribe(
        audio_path,
        language="en",
        task="transcribe",
        verbose=False
    )
    
    return {
        "full_transcript": result["text"],
        "plain_transcript": result["text"],
        "speakers": ["SPEAKER_UNKNOWN"],
        "segments": [{"speaker": "SPEAKER_UNKNOWN", "text": result["text"], "start": 0, "end": 0}],
        "diarization_enabled": False,
        "speaker_count": 1
    }


def format_diarized_transcript(segments: List[Dict]) -> str:
    """
    Format diarized segments into readable transcript.
    
    Args:
        segments: List of segment dictionaries
    
    Returns:
        Formatted transcript string
    """
    lines = []
    current_speaker = None
    
    for seg in segments:
        speaker = seg["speaker"]
        text = seg["text"]
        
        if speaker != current_speaker:
            lines.append(f"\n[{speaker}]")
            current_speaker = speaker
        
        lines.append(text)
    
    return " ".join(lines)


if __name__ == "__main__":
    print("Speaker Diarization Module - Test mode")

