# AI Call Analysis System

Enterprise-level call center quality analysis system using Whisper transcription and dual-database architecture (PostgreSQL + MongoDB) for comprehensive agent performance evaluation.

---
## Screenshots 
<img width="1883" height="1012" alt="image" src="https://github.com/user-attachments/assets/11b7f78a-7396-452e-9801-c4e024d2b8c5" />

<img width="1910" height="998" alt="image" src="https://github.com/user-attachments/assets/889ae4f9-58b6-43e6-bd2f-abd4fd2265d1" />

<img width="1851" height="1012" alt="image" src="https://github.com/user-attachments/assets/bbddc78b-e5ce-4a58-94c9-ea0efd30305d" />

<img width="1861" height="1012" alt="image" src="https://github.com/user-attachments/assets/c58482a6-a3e8-4d40-b159-3b691cef4cb4" />

<img width="1857" height="716" alt="image" src="https://github.com/user-attachments/assets/eb2bb76c-4cbc-4327-868e-3b1fb3c16e52" />

<img width="1882" height="982" alt="image" src="https://github.com/user-attachments/assets/a89c0ea6-21fe-4847-a710-4b1d25cdb0ae" />

<img width="1894" height="713" alt="image" src="https://github.com/user-attachments/assets/92c07bbe-e8ae-4746-a725-0690f723e54c" />

<img width="1888" height="1016" alt="image" src="https://github.com/user-attachments/assets/993359ac-ff1c-4eda-9801-72fc39bafb44" />

<img width="1892" height="713" alt="image" src="https://github.com/user-attachments/assets/7b3af64f-f533-44d9-993c-a89d0b283e83" />

<img width="1877" height="1000" alt="image" src="https://github.com/user-attachments/assets/d70f4108-0407-4e98-bb26-823c2af3177b" />

<img width="1899" height="943" alt="image" src="https://github.com/user-attachments/assets/7b96db0e-46da-46e4-9177-bff3e4fa1ba4" />

<img width="1892" height="1024" alt="image" src="https://github.com/user-attachments/assets/356e435d-4119-4f28-9052-52280ee24a56" />

<img width="1896" height="941" alt="image" src="https://github.com/user-attachments/assets/077936c7-2af0-4262-9882-1e5ceb34a3f3" />













## Features

**Tested & Validated:**

- System tested with 18 different audio files
- Database contains comprehensive analysis results with complete call records, scores, and transcripts

**Core Analysis Module:**

- **Script Adherence Analysis** - Intelligent triple-layer matching system:
  - Layer 1: Exact phrase matching for precise verification
  - Layer 2: Fuzzy matching (85% threshold) for natural language variations
  - Layer 3: LLM-powered verification using Groq's LLaMA 3.3 70B when Layers 1 & 2 score < 80%
  - Supports built-in scripts (Appointment Booking, Complaint Handling) and custom script creation
  - Detailed scoring breakdown with element-level analysis
  - Identifies missing elements and provides actionable recommendations

**AI Components:**

- OpenAI Whisper (base model) for audio transcription at 16kHz
- Groq API (llama-3.3-70b-versatile) as primary LLM with 14,400 requests/day limit
- OpenRouter API (llama-3.2-3b-instruct:free) as fallback LLM
- Optional speaker diarization with pyannote.audio

**Admin & Analytics:**

- Admin panel with agent management, team analytics, and system monitoring
- Script editor for built-in (Appointment Booking, Complaint Handling) and custom scripts
- Real-time dashboard with KPI cards and performance metrics
- Database export to CSV functionality

---

## System Workflow

The AI Call Analysis System processes calls through the following automated pipeline:

### Step 1: Audio Upload
- User uploads call recording via web interface
- Selects agent details and script type (Appointment Booking, Complaint Handling, or Custom)
- Optional speaker diarization can be enabled for multi-speaker calls
- System accepts multiple audio formats (MP3, WAV, M4A, OGG, FLAC)

### Step 2: Audio Preprocessing
- Converts audio to 16kHz sample rate for Whisper compatibility
- Applies audio normalization and quality enhancement
- Trims silence from edges
- Applies high-pass filter (80Hz cutoff) to remove background noise
- Calculates Signal-to-Noise Ratio (SNR) for quality assessment

### Step 3: Transcription
- OpenAI Whisper base model transcribes preprocessed audio
- Generates complete text transcript with word count
- Language detection (default: English)
- Transcript saved to MongoDB for future reference

### Step 4: Script Adherence Analysis (Triple-Layer)
- **Layer 1 - Exact Matching:** Searches for exact phrases from script template
- **Layer 2 - Fuzzy Matching:** Uses RapidFuzz (85% threshold) for natural language variations
- **Layer 3 - LLM Verification:** If score < 80%, triggers intelligent AI verification:
  - **Primary:** Groq's LLaMA 3.3 70B (14,400 requests/day)
  - **Fallback:** OpenRouter's LLaMA 3.2 3B (unlimited, free tier) if Groq fails/rate-limited
  - LLM analyzes semantic meaning to verify if agent conveyed required message in their own words
- Supports 3 script types:
  - **Built-in:** Appointment Booking (12 elements)
  - **Built-in:** Complaint Handling (8 elements)
  - **Custom:** User-created scripts with AI-powered analysis
- Each script element is scored individually based on its weight
- Missing elements are flagged with severity levels

### Step 5: Score Calculation
- Aggregates scores from all script elements
- Calculates overall performance score (0-100)
- Assigns rating: Poor (<60), Good (60-70), Very Good (70-80), Excellent (80-90), Outstanding (90+)
- Determines percentile rank among all agent calls

### Step 6: Insights Generation
- Identifies missing script elements as issues
- Generates actionable recommendations for improvement
- Highlights positive aspects of the call
- Creates detailed breakdown report

### Step 7: Database Storage
- **PostgreSQL:** Stores call metadata, scores, agent stats, and issues
- **MongoDB:** Stores full transcript and detailed analysis report
- Updates agent performance metrics (average score, total calls, high/low performers)
- Maintains historical data for trend analysis

### Step 8: Report Generation
- Creates comprehensive HTML report with visualizations
- Displays progress bars for each script element
- Shows LLM verification badges when AI was triggered
- Provides download links for transcript and detailed analysis

---

## Technology Stack

**Backend:** Flask 3.0.0, Python 3.8+

**Databases:** PostgreSQL (structured data), MongoDB (transcripts)

**AI/NLP:** Whisper base, Groq/OpenRouter APIs, RapidFuzz (fuzzy matching), NLTK

**Audio:** FFmpeg, librosa, pydub

---

## Installation

**Prerequisites:**

- Python 3.8 or higher
- PostgreSQL installed and running
- MongoDB installed and running
- FFmpeg installed and in PATH
- 4GB+ RAM recommended

**Setup Steps:**

1. Clone or navigate to project directory

2. Create and activate virtual environment:
```powershell
python -m venv venv
.\venv\Scripts\activate
```

3. Install dependencies:
```powershell
pip install -r requirements.txt
```

4. Set up environment variables (create .env file):
```
GROQ_API_KEY=your_groq_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
```

---

## Database Setup

**PostgreSQL Configuration:**

Create database:
```sql
CREATE DATABASE call_analysis_db;
```

Create tables:
```sql
CREATE TABLE agents (
    agent_id SERIAL PRIMARY KEY,
    agent_name VARCHAR(100) NOT NULL,
    email VARCHAR(150),
    team VARCHAR(50),
    average_score DECIMAL(5, 2) DEFAULT 0.0,
    total_calls INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE calls (
    call_id SERIAL PRIMARY KEY,
    agent_id INTEGER REFERENCES agents(agent_id),
    call_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    audio_filename VARCHAR(255),
    overall_score DECIMAL(5, 2),
    script_adherence_score DECIMAL(5, 2),
    communication_score DECIMAL(5, 2),
    sentiment_score DECIMAL(5, 2),
    outcome_score DECIMAL(5, 2),
    empathy_score DECIMAL(5, 2),
    audio_duration DECIMAL(10, 2),
    word_count INTEGER,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE missing_elements (
    id SERIAL PRIMARY KEY,
    call_id INTEGER REFERENCES calls(call_id),
    element_name VARCHAR(100),
    element_description TEXT,
    points_lost DECIMAL(5, 2),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE custom_scripts (
    script_id SERIAL PRIMARY KEY,
    script_name VARCHAR(100) NOT NULL,
    script_config JSONB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**MongoDB Setup:**

MongoDB will automatically create collections (transcripts, reports) on first use. Default connection: localhost:27017

---

## Running the Application

**Start the server:**
```powershell
python app.py
```

**Default Routes:**

- / - Upload page
- /dashboard - Analytics dashboard
- /admin - Admin panel (agents, teams, scripts, settings)
- /script-editor - Script management interface
- /api/export_data - Export database to CSV

---

## Usage Guide

**Upload and Analyze Calls:**

1. Navigate to homepage (/)
2. Select agent from dropdown
3. Choose script type (Appointment Booking, Complaint Handling, or Custom)
4. Optional: Enable speaker diarization
5. Upload audio file (MP3, WAV, M4A)
6. View detailed analysis report with scores and recommendations

**Admin Panel:**

- Add/edit/delete agents and teams
- View system statistics and API status
- Manage script configurations
- Export all data to CSV

**Script Editor:**

- View built-in scripts
- Create custom scripts with JSON configuration
- Define script elements, weights, and matching phrases

---

## Project Structure

```
AI-Call-Analysis-System/
├── analyzers/
│   ├── script_adherence_production.py (Appointment Booking analyzer)
│   ├── complaint_script_adherence.py (Complaint Handling analyzer)
│   └── custom_script_analyzer.py (Custom script analyzer)
├── models/
│   ├── transcriber.py (Whisper transcription + audio processing)
│   └── speaker_diarization.py (Optional multi-speaker detection)
├── database/
│   ├── config.py (PostgreSQL + MongoDB managers)
│   └── __init__.py (Database initialization)
├── templates/
│   ├── upload.html (Upload interface)
│   ├── dashboard.html (Analytics dashboard)
│   ├── admin.html (Admin panel)
│   └── script_editor.html (Script management)
├── static/ (CSS, JavaScript assets)
├── app.py (Flask application)
└── requirements.txt
```

---

## API Endpoints

**GET /api/dashboard_stats** - Dashboard statistics (total calls, avg score, agents, score distribution)

**GET /api/agents** - List all agents with performance metrics

**POST /api/agents** - Create new agent (JSON: name, email, team)

**DELETE /api/agents/<id>** - Delete agent by ID

**GET /api/system_stats** - System status (database connections, API health, LLM availability)

**GET /api/export_data** - Export all data to CSV files (agents, calls, missing_elements, transcripts)

---

## Configuration

**Database Credentials (app.py):**
```python
POSTGRES_CONFIG = {
    'host': 'localhost',
    'database': 'call_analysis_db',
    'user': 'postgres',
    'password': '123456',
    'port': 5432
}

MONGO_URI = 'mongodb://localhost:27017/'
MONGO_DB = 'call_analysis_db'
```

**LLM Verification Settings (analyzers/):**
```python
LLM_VERIFICATION_THRESHOLD = 80
FUZZY_MATCH_THRESHOLD = 85
```

**Whisper Model (models/transcriber.py):**
```python
model_name = "base"  # Options: tiny, base, small, medium, large
target_sr = 16000    # Sample rate for transcription
```

---

## Troubleshooting

**Database Connection Errors:**

Verify PostgreSQL and MongoDB are running:
```powershell
psql -U postgres -d call_analysis_db
mongo
```

**LLM API Errors:**

Check environment variables are set correctly. System falls back to exact + fuzzy matching if APIs unavailable.

**Audio Transcription Fails:**

Ensure FFmpeg is installed and accessible. Test with:
```powershell
ffmpeg -version
```

## Performance Notes

**LLM API Limits:**

- Groq: 14,400 requests/day (llama-3.3-70b-versatile)
- OpenRouter: Unlimited (llama-3.2-3b-instruct:free)
- LLM verification only triggers when Phase 1 score < 80%

**Whisper Model Speed:**

- Tiny: Fastest, lower accuracy
- Base: Balanced (default)
- Small/Medium: Higher accuracy, slower
- Large: Best accuracy, requires GPU

**Database Optimization:**

Index on call_date and agent_id recommended for large datasets:
```sql
CREATE INDEX idx_call_date ON calls(date);
CREATE INDEX idx_agent_id ON calls(agent_id);
```

## Future Scope

1. Real-Time Call Analysis

  - Live audio streaming integration for ongoing call monitoring
  - Real-time script adherence tracking with instant agent feedback
  - Dynamic alerts for deviations during active calls
  - WebSocket-based live dashboard updates


2. Cloud Deployment & Scalability

  - AWS/Azure/GCP deployment with containerization (Docker/Kubernetes)
  - Auto-scaling infrastructure for handling thousands of concurrent calls
  - Cloud-based storage integration (S3, Azure Blob) for audio files
  - Serverless architecture for cost-effective processing


3. Multi-Language Support

  - Whisper-based transcription for 50+ languages
  - Multilingual LLM verification with language-specific script templates
  - Automatic language detection and routing
  - Regional dialect and accent handling


4. Advanced Analytics & AI Features

  - Predictive analytics for agent performance forecasting
  - Emotion detection and stress level analysis during calls
  - Automated coaching recommendations using GPT-4
  - Voice biometrics for caller authentication and fraud detection
  
