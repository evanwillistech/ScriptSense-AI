import whisper
import shutil
import os
from datetime import datetime
import warnings
from .audio_processor import AudioProcessor
warnings.filterwarnings("ignore")

if shutil.which("ffmpeg") is None:
    raise RuntimeError("FFmpeg not found. Please install FFmpeg and add it to your system PATH.")

class AudioTranscriber:
    def __init__(self, model_name="base", hf_token=None):
        print(f"Loading Whisper {model_name} model...")
        self.model = whisper.load_model(model_name)
        self.audio_processor = AudioProcessor(target_sr=16000)
        print("✓ Whisper model loaded successfully")
    
    def transcribe(self, audio_path):
        try:
            # Step 1: Audio Preprocessing
            print("\n" + "="*60)
            print("🎵 AUDIO PREPROCESSING MODULE")
            print("="*60)
            
            preprocessing_result = self.audio_processor.process_audio(audio_path)
            processed_audio_path = preprocessing_result['processed_path']
            
            print("\nAudio Quality Report:")
            print(f"  • SNR: {preprocessing_result['snr']:.2f} dB")
            print(f"  • Quality Rating: {preprocessing_result['quality_rating']}")
            print(f"  • Sample Rate: {preprocessing_result['target_sr']} Hz")
            print(f"  • Duration: {preprocessing_result['duration']:.2f} seconds")
            
            # Step 2: Transcription
            print("\n" + "="*60)
            print("TRANSCRIPTION MODULE")
            print("="*60)
            print(f"Transcribing preprocessed audio...")
            
            result = self.model.transcribe(
                processed_audio_path,
                language="en",
                task="transcribe",
                verbose=False
            )
            
            full_transcript = result["text"]
            
            print("✓ Transcription completed")
            
            # Clean up processed audio file
            try:
                if os.path.exists(processed_audio_path) and processed_audio_path != audio_path:
                    os.remove(processed_audio_path)
            except:
                pass
            
            return {
                "full_transcript": full_transcript,
                "language": result.get("language", "en"),
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "audio_quality": {
                    "snr_db": preprocessing_result['snr'],
                    "quality_rating": preprocessing_result['quality_rating'],
                    "sample_rate": preprocessing_result['target_sr'],
                    "duration": preprocessing_result['duration'],
                    "metrics": preprocessing_result['quality_metrics']
                }
            }
            
        except Exception as e:
            print(f"✗ Transcription failed: {str(e)}")
            raise Exception(f"Transcription error: {str(e)}")

def transcribe_audio(audio_path, model_name="base", hf_token=None):
    transcriber = AudioTranscriber(model_name, hf_token=hf_token)
    return transcriber.transcribe(audio_path)
