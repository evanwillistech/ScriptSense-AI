import os
import numpy as np
import librosa
import soundfile as sf
from scipy import signal
import warnings
warnings.filterwarnings("ignore")

class AudioProcessor:
    """
    Advanced audio preprocessing module for optimal transcription quality.
    Handles format conversion, noise reduction, normalization, and quality checks.
    """
    
    def __init__(self, target_sr=16000):
        """
        Initialize audio processor.
        
        Args:
            target_sr (int): Target sample rate in Hz (default: 16000 for Whisper)
        """
        self.target_sr = target_sr
        self.processing_log = []
    
    def process_audio(self, audio_path, output_path=None):
        """
        Complete audio processing pipeline.
        
        Args:
            audio_path (str): Path to input audio file
            output_path (str): Path to save processed audio (optional)
        
        Returns:
            dict: Processing results and metrics
        """
        self.processing_log = []
        
        try:
            # Step 1: Load audio
            print(f"📁 Loading audio: {audio_path}")
            audio, original_sr = librosa.load(audio_path, sr=None)
            self._log(f"Original sample rate: {original_sr} Hz")
            self._log(f"Original duration: {len(audio)/original_sr:.2f} seconds")
            
            # Step 2: Convert to mono if stereo
            if len(audio.shape) > 1:
                audio = librosa.to_mono(audio)
                self._log("Converted stereo to mono")
            
            # Step 3: Resample to target sample rate
            if original_sr != self.target_sr:
                audio = librosa.resample(audio, orig_sr=original_sr, target_sr=self.target_sr)
                self._log(f"Resampled to {self.target_sr} Hz")
            
            # Step 4: Calculate Signal-to-Noise Ratio (SNR)
            snr = self._calculate_snr(audio)
            self._log(f"Signal-to-Noise Ratio: {snr:.2f} dB")
            
            # Step 5: Noise reduction (if SNR is poor)
            if snr < 20:  # Poor SNR threshold
                audio = self._reduce_noise(audio)
                snr_after = self._calculate_snr(audio)
                self._log(f"Applied noise reduction (SNR improved to {snr_after:.2f} dB)")
            
            # Step 6: Normalize audio
            audio = self._normalize_audio(audio)
            self._log("Applied audio normalization")
            
            # Step 7: Remove silence from beginning and end
            audio, _ = librosa.effects.trim(audio, top_db=30)
            self._log("Trimmed silence from edges")
            
            # Step 8: Apply high-pass filter to remove low-frequency noise
            audio = self._apply_highpass_filter(audio)
            self._log("Applied high-pass filter (80 Hz cutoff)")
            
            # Step 9: Check audio quality
            quality_metrics = self._assess_audio_quality(audio)
            
            # Step 10: Save processed audio if output path provided
            if output_path is None:
                base, ext = os.path.splitext(audio_path)
                output_path = f"{base}_processed.wav"
            
            sf.write(output_path, audio, self.target_sr)
            self._log(f"Saved processed audio to: {output_path}")
            
            print("✓ Audio processing completed successfully")
            
            return {
                'processed_path': output_path,
                'original_sr': original_sr,
                'target_sr': self.target_sr,
                'duration': len(audio) / self.target_sr,
                'snr': snr,
                'quality_metrics': quality_metrics,
                'processing_log': self.processing_log,
                'quality_rating': self._get_quality_rating(quality_metrics)
            }
            
        except Exception as e:
            print(f"✗ Audio processing failed: {str(e)}")
            raise Exception(f"Audio processing error: {str(e)}")
    
    def _calculate_snr(self, audio):
        """Calculate Signal-to-Noise Ratio in dB."""
        # Use a simple approach: signal power vs noise floor
        signal_power = np.mean(audio ** 2)
        
        # Estimate noise from quietest 10% of samples
        sorted_power = np.sort(audio ** 2)
        noise_power = np.mean(sorted_power[:int(len(sorted_power) * 0.1)])
        
        if noise_power == 0:
            return 60.0  # Very clean signal
        
        snr = 10 * np.log10(signal_power / noise_power)
        return snr
    
    def _reduce_noise(self, audio):
        """Apply spectral gating noise reduction."""
        # Simple noise reduction using spectral subtraction
        # Get noise profile from first 0.5 seconds (assumed to be quieter)
        noise_sample_length = min(int(0.5 * self.target_sr), len(audio) // 4)
        noise_profile = audio[:noise_sample_length]
        
        # Compute STFT
        D = librosa.stft(audio)
        magnitude, phase = np.abs(D), np.angle(D)
        
        # Estimate noise spectrum
        noise_stft = librosa.stft(noise_profile)
        noise_magnitude = np.abs(noise_stft)
        noise_mean = np.mean(noise_magnitude, axis=1, keepdims=True)
        
        # Subtract noise (spectral subtraction)
        magnitude_cleaned = np.maximum(magnitude - noise_mean * 1.5, 0)
        
        # Reconstruct audio
        D_cleaned = magnitude_cleaned * np.exp(1j * phase)
        audio_cleaned = librosa.istft(D_cleaned)
        
        return audio_cleaned
    
    def _normalize_audio(self, audio):
        """Normalize audio to -3 dB peak."""
        peak = np.abs(audio).max()
        if peak > 0:
            # Target peak at 0.707 (-3 dB)
            target_peak = 0.707
            audio = audio * (target_peak / peak)
        return audio
    
    def _apply_highpass_filter(self, audio, cutoff=80):
        """Apply high-pass filter to remove low-frequency noise."""
        nyquist = self.target_sr / 2
        normalized_cutoff = cutoff / nyquist
        
        # Design Butterworth filter
        b, a = signal.butter(4, normalized_cutoff, btype='high')
        filtered = signal.filtfilt(b, a, audio)
        
        return filtered
    
    def _assess_audio_quality(self, audio):
        """Assess various audio quality metrics."""
        # 1. Peak amplitude
        peak_amplitude = np.abs(audio).max()
        
        # 2. RMS (Root Mean Square) level
        rms_level = np.sqrt(np.mean(audio ** 2))
        
        # 3. Clipping detection
        clipping_percentage = (np.abs(audio) > 0.99).sum() / len(audio) * 100
        
        # 4. Dynamic range
        dynamic_range = 20 * np.log10(peak_amplitude / (rms_level + 1e-10))
        
        # 5. Zero crossing rate (indicator of noisiness)
        zcr = librosa.zero_crossings(audio).sum() / len(audio)
        
        return {
            'peak_amplitude': float(peak_amplitude),
            'rms_level': float(rms_level),
            'clipping_percentage': float(clipping_percentage),
            'dynamic_range_db': float(dynamic_range),
            'zero_crossing_rate': float(zcr)
        }
    
    def _get_quality_rating(self, metrics):
        """Get overall quality rating based on metrics."""
        score = 100
        
        # Penalize clipping
        if metrics['clipping_percentage'] > 1:
            score -= 30
        elif metrics['clipping_percentage'] > 0.1:
            score -= 15
        
        # Penalize low RMS (too quiet)
        if metrics['rms_level'] < 0.05:
            score -= 20
        
        # Penalize very high zero crossing rate (noisy)
        if metrics['zero_crossing_rate'] > 0.15:
            score -= 15
        
        if score >= 85:
            return "Excellent"
        elif score >= 70:
            return "Good"
        elif score >= 50:
            return "Fair"
        else:
            return "Poor"
    
    def _log(self, message):
        """Add message to processing log."""
        self.processing_log.append(message)
        print(f"  • {message}")


def process_audio_file(audio_path, target_sr=16000, output_path=None):
    """
    Convenience function to process audio file.
    
    Args:
        audio_path (str): Path to input audio
        target_sr (int): Target sample rate (default: 16000)
        output_path (str): Output path (optional)
    
    Returns:
        dict: Processing results
    """
    processor = AudioProcessor(target_sr=target_sr)
    return processor.process_audio(audio_path, output_path)
