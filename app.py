from flask import Flask, render_template, request, jsonify, redirect, url_for
import os
from werkzeug.utils import secure_filename
from datetime import datetime
import json

from models.transcriber import transcribe_audio
from analyzers.script_adherence_production import analyze_script_adherence_simple
from analyzers.complaint_script_adherence import analyze_complaint_script_adherence_simple
from analyzers.custom_script_analyzer import analyze_custom_script
from database.config import PostgreSQLManager, MongoDBManager
from utils.script_manager import (
    parse_script_with_ai, 
    save_custom_script, 
    load_custom_script, 
    list_custom_scripts,
    delete_custom_script
)

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024
app.config['ALLOWED_EXTENSIONS'] = {'mp3', 'wav', 'm4a', 'ogg', 'flac', 'mpeg', 'mpg'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('reports', exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if request.method == 'POST':
        if 'audio_file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['audio_file']
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type'}), 400
        
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        file.save(filepath)
        
        call_id = f"CALL_{timestamp}"
        agent_id = request.form.get('agent_id', 'AGT_UNKNOWN')
        agent_name = request.form.get('agent_name', 'Unknown Agent')
        team = request.form.get('team', 'General Support')
        
        return jsonify({
            'success': True,
            'call_id': call_id,
            'filename': filename,
            'agent_id': agent_id,
            'agent_name': agent_name,
            'team': team
        })
    
    return render_template('upload.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    try:
        data = request.json
        call_id = data.get('call_id')
        filename = data.get('filename')
        agent_id = data.get('agent_id', 'AGT_UNKNOWN')
        agent_name = data.get('agent_name', 'Unknown Agent')
        team = data.get('team', 'General Support')
        enable_diarization = data.get('enable_diarization', '0') == '1'
        
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        if not os.path.exists(filepath):
            return jsonify({'error': 'File not found'}), 404
        
        print(f"\n{'='*60}")
        print(f"Starting analysis for {call_id}")
        print(f"{'='*60}\n")
        
        print("Step 1: Transcribing audio...")
        
        # Use diarization if enabled
        if enable_diarization:
            try:
                from models.speaker_diarization import transcribe_with_diarization
                print("Speaker diarization enabled...")
                diarization_result = transcribe_with_diarization(filepath, model_size="base")
                full_transcript = diarization_result['plain_transcript']  # Use plain text for analysis
                transcript_result = {
                    'full_transcript': full_transcript,
                    'diarized_transcript': diarization_result['full_transcript'],  # With speaker labels
                    'speakers': diarization_result['speakers'],
                    'speaker_count': diarization_result['speaker_count'],
                    'audio_quality': {}  # Basic quality check
                }
            except Exception as e:
                print(f"Diarization failed: {str(e)}. Using standard transcription...")
                transcript_result = transcribe_audio(filepath, model_name="base")
                full_transcript = transcript_result['full_transcript']
        else:
            transcript_result = transcribe_audio(filepath, model_name="base")
            full_transcript = transcript_result['full_transcript']
        
        audio_quality = transcript_result.get('audio_quality', {})
        
        print(f"\n✓ Transcription complete")
        print(f"  - Total words: {len(full_transcript.split())}")
        if enable_diarization and 'speaker_count' in transcript_result:
            print(f"  - Speakers detected: {transcript_result['speaker_count']}")
        print(f"  - Audio Quality: {audio_quality.get('quality_rating', 'N/A')}")
        print(f"  - SNR: {audio_quality.get('snr_db', 0):.2f} dB\n")
        
        audio_duration = get_audio_duration(filepath)
        
        print("Step 2: Running Script Adherence Analysis...\n")
        
        # Determine which script to use based on call type
        if team == "Complaint / Grievances":
            script_result_raw = analyze_complaint_script_adherence_simple(full_transcript)
        elif team.startswith("CUSTOM_"):
            # Custom script
            script_id = team.replace("CUSTOM_", "")
            script_config = load_custom_script(script_id)
            script_result_raw = analyze_custom_script(full_transcript, script_config)
        else:  # Default to Appointment Booking
            script_result_raw = analyze_script_adherence_simple(full_transcript)
        
        if script_result_raw.get('llm_used', False):
            llm_calls = script_result_raw.get('llm_calls_made', 0)
            print(f"\nAI verification triggered: Made {llm_calls} LLM API calls")
            print(f"Reason: Initial score was below 80% threshold")
            print(f"LLM double-checked missing elements for fairness\n")
        
        print("\n✓ Script adherence analysis complete\n")
        
        print("Step 3: Calculating overall score...")
        
        overall_score = script_result_raw['score']
        
        if overall_score >= 90:
            overall_rating = "Excellent"
        elif overall_score >= 80:
            overall_rating = "Very Good"
        elif overall_score >= 70:
            overall_rating = "Good"
        elif overall_score >= 60:
            overall_rating = "Satisfactory"
        else:
            overall_rating = "Needs Improvement"
        
        percentile_rank = min(99, int(overall_score))
        
        print(f"✓ Overall Score: {overall_score:.1f}/100 ({overall_rating})\n")
        
        print("Step 4: Generating insights...")
        
        issues = []
        recommendations = []
        highlights = []
        
        missing_elements = script_result_raw.get('missing_elements', [])
        
        print(f"  DEBUG: missing_elements = {missing_elements}")
        
        if missing_elements:
            for element in missing_elements:
                severity = 'High' if element.get('weight', 0) >= 15 else 'Medium'
                issues.append({
                    'severity': severity,
                    'parameter': 'Script Adherence',
                    'issue': f"Missing: {element['description']} ({element.get('weight', 0)} points)"
                })
            
            if script_result_raw['score'] < 60:
                recommendations.append({
                    'priority': 'High',
                    'area': 'Script Adherence',
                    'suggestion': f"Critical: Retrain on {len(missing_elements)} missing script elements"
                })
            else:
                recommendations.append({
                    'priority': 'Medium',
                    'area': 'Script Adherence',
                    'suggestion': f"Review and practice {len(missing_elements)} missed script elements"
                })
        
        if script_result_raw['score'] >= 90:
            highlights.append({
                'area': 'Script Adherence',
                'achievement': f"Excellent script adherence ({script_result_raw['score']:.1f}%)"
            })
        elif script_result_raw['score'] >= 80:
            highlights.append({
                'area': 'Script Adherence',
                'achievement': f"Good script adherence ({script_result_raw['score']:.1f}%)"
            })
        
        print(f"  - {len(issues)} issues identified")
        print(f"  DEBUG: issues = {issues}")
        print(f"  - {len(recommendations)} recommendations generated")
        print(f"  - {len(highlights)} positive highlights\n")
        
        print("Step 5: Saving to databases...")
        
        pg_manager = PostgreSQLManager()
        mongo_manager = MongoDBManager()
        
        if pg_manager.connect():
            now = datetime.now()
            
            call_data = {
                'call_id': call_id,
                'date': now.strftime('%Y-%m-%d'),
                'time': now.strftime('%H:%M:%S'),
                'agent_id': agent_id,
                'agent_name': agent_name,
                'team': team,
                'duration': format_duration(audio_duration),
                'word_count': len(full_transcript.split())
            }
            
            if pg_manager.insert_call(call_data):
                print("  ✓ Call metadata saved")
            
            if pg_manager.insert_scores(call_id, script_result_raw, overall_score, overall_rating, percentile_rank):
                print("  ✓ Performance scores saved")
            
            for issue in issues:
                issue_data = {
                    'call_id': call_id,
                    'severity': issue['severity'],
                    'issue_description': issue['issue'],
                    'element_weight': issue.get('weight', 0)
                }
                pg_manager.insert_issue(issue_data)
            
            # Save missing elements
            missing_elements = script_result_raw.get('missing_elements', [])
            for elem in missing_elements:
                pg_manager.insert_missing_element(call_id, {
                    'name': elem.get('description', '').replace(' ', '_').lower(),
                    'description': elem.get('description', ''),
                    'weight': elem.get('weight', 0)
                })
            
            if len(issues) > 0:
                print(f"  ✓ {len(issues)} issues logged")
            
            pg_manager.update_agent_stats(agent_id, agent_name, team, overall_score)
            print("  ✓ Agent stats updated")
            
            pg_manager.close()
            print("  ✓ PostgreSQL: All data saved")
        
        if mongo_manager.connect():
            transcript_data = {
                'full_text': full_transcript,
                'word_count': len(full_transcript.split()),
                'language': 'en'
            }
            mongo_manager.insert_transcript(call_id, transcript_data)
            
            detailed_report = {
                'metadata': {
                    'call_id': call_id,
                    'date': now.strftime('%Y-%m-%d'),
                    'time': now.strftime('%H:%M:%S'),
                    'agent_id': agent_id,
                    'agent_name': agent_name,
                    'team': team,
                    'duration': format_duration(audio_duration)
                },
                'transcript_info': {
                    'word_count': len(full_transcript.split()),
                    'language': 'en'
                },
                'audio_quality': audio_quality,
                'script_adherence': script_result_raw,
                'overall_performance': {
                    'score': overall_score,
                    'rating': overall_rating,
                    'percentile_rank': percentile_rank
                },
                'issues': issues,
                'positive_highlights': highlights,
                'recommendations': recommendations
            }
            mongo_manager.insert_detailed_report(call_id, detailed_report)
            
            mongo_manager.close()
            print("  ✓ MongoDB: Transcript and report saved\n")
        
        print(f"{'='*60}")
        print(f"Analysis Complete for {call_id}")
        print(f"{'='*60}\n")
        
        return jsonify({
            'success': True,
            'call_id': call_id,
            'overall_score': overall_score,
            'overall_rating': overall_rating,
            'script_adherence': script_result_raw,
            'llm_used': script_result_raw.get('llm_used', False),
            'llm_calls_made': script_result_raw.get('llm_calls_made', 0),
            'issues': issues,
            'recommendations': recommendations,
            'highlights': highlights
        })
        
    except Exception as e:
        print(f"\n✗ Analysis failed: {str(e)}\n")
        return jsonify({'error': str(e)}), 500

@app.route('/report/<call_id>')
def view_report(call_id):
    mongo_manager = MongoDBManager()
    
    if mongo_manager.connect():
        report = mongo_manager.get_detailed_report(call_id)
        transcript_doc = mongo_manager.get_transcript(call_id)
        
        mongo_manager.close()
        
        if report:
            # New flat structure - no 'report' wrapper
            report_data = {
                'call_id': report['call_id'],
                'metadata': report['metadata'],
                'performance_scores': {
                    'script_adherence': report['script_adherence'],
                    'overall_performance_score': report['overall_performance']['score'],
                    'overall_rating': report['overall_performance']['rating'],
                    'percentile_rank': report['overall_performance']['percentile_rank']
                },
                'key_issues_identified': report.get('issues', []),
                'positive_highlights': report.get('positive_highlights', []),
                'recommendations': report.get('recommendations', [])
            }
            
            if transcript_doc:
                report_data['transcript'] = {
                    'full_text': transcript_doc.get('full_text', '')
                }
            else:
                report_data['transcript'] = None
            
            return render_template('report.html', report=report_data)
    
    return "Report not found", 404

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/admin')
def admin():
    return render_template('admin.html')

@app.route('/script-editor')
def script_editor():
    scripts = list_custom_scripts()
    return render_template('script_editor.html', scripts=scripts)

@app.route('/api/create_script', methods=['POST'])
def create_script():
    try:
        data = request.json
        script_name = data.get('script_name', '').strip()
        script_type = data.get('script_type', '').strip()
        script_text = data.get('script_text', '').strip()
        
        if not script_name or not script_type or not script_text:
            return jsonify({'error': 'Missing required fields'}), 400
        
        # Parse script with AI
        elements = parse_script_with_ai(script_text, script_name, script_type)
        
        # Save script
        script_id, filepath = save_custom_script(script_name, script_type, script_text, elements)
        
        return jsonify({
            'success': True,
            'script_id': script_id,
            'message': f'Script "{script_name}" created successfully with {len(elements)} elements'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/get_script/<script_id>')
def get_script(script_id):
    try:
        script_config = load_custom_script(script_id)
        return jsonify(script_config)
    except FileNotFoundError:
        return jsonify({'error': 'Script not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/delete_script/<script_id>', methods=['DELETE'])
def delete_script_route(script_id):
    try:
        success = delete_custom_script(script_id)
        if success:
            return jsonify({'success': True, 'message': 'Script deleted successfully'})
        else:
            return jsonify({'error': 'Script not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/list_scripts')
def list_scripts():
    try:
        scripts = list_custom_scripts()
        return jsonify({'scripts': scripts})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/dashboard_stats')
def dashboard_stats():
    pg_manager = PostgreSQLManager()
    
    if not pg_manager.connect():
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        # Get total calls
        pg_manager.cursor.execute('SELECT COUNT(*) FROM calls')
        total_calls = pg_manager.cursor.fetchone()[0]
        
        # Get total agents
        pg_manager.cursor.execute('SELECT COUNT(*) FROM agents')
        total_agents = pg_manager.cursor.fetchone()[0]
        
        # Get average score
        pg_manager.cursor.execute('SELECT AVG(overall_score) FROM scores')
        avg_score = pg_manager.cursor.fetchone()[0] or 0
        
        # Get top performer
        pg_manager.cursor.execute('''
            SELECT a.agent_name, a.average_score 
            FROM agents a 
            ORDER BY a.average_score DESC 
            LIMIT 1
        ''')
        top_performer_row = pg_manager.cursor.fetchone()
        top_performer = top_performer_row[0] if top_performer_row else 'N/A'
        
        # Score distribution
        pg_manager.cursor.execute('''
            SELECT 
                COUNT(CASE WHEN overall_score >= 90 THEN 1 END) as excellent,
                COUNT(CASE WHEN overall_score >= 75 AND overall_score < 90 THEN 1 END) as good,
                COUNT(CASE WHEN overall_score >= 60 AND overall_score < 75 THEN 1 END) as average,
                COUNT(CASE WHEN overall_score < 60 THEN 1 END) as poor
            FROM scores
        ''')
        dist = pg_manager.cursor.fetchone()
        score_distribution = {
            'excellent': dist[0],
            'good': dist[1],
            'average': dist[2],
            'poor': dist[3]
        }
        
        # Team/Group Performance Analysis
        pg_manager.cursor.execute('''
            SELECT 
                a.team,
                COUNT(DISTINCT a.agent_id) as agent_count,
                AVG(a.average_score) as avg_score,
                SUM(a.total_calls) as total_calls,
                SUM(a.calls_above_80) as excellent_calls,
                SUM(a.calls_below_60) as poor_calls
            FROM agents a
            WHERE a.total_calls > 0
            GROUP BY a.team
            ORDER BY avg_score DESC
        ''')
        team_performance = [
            {
                'team': row[0],
                'agent_count': row[1],
                'avg_score': float(row[2] or 0),
                'total_calls': row[3],
                'excellent_calls': row[4],
                'poor_calls': row[5],
                'excellent_rate': round((row[4] / row[3] * 100) if row[3] > 0 else 0, 1),
                'poor_rate': round((row[5] / row[3] * 100) if row[3] > 0 else 0, 1)
            }
            for row in pg_manager.cursor.fetchall()
        ]
        
        # All agents sorted by performance
        pg_manager.cursor.execute('''
            SELECT a.agent_id, a.agent_name, a.team, a.average_score, a.total_calls
            FROM agents a
            WHERE a.total_calls > 0
            ORDER BY a.average_score DESC
        ''')
        top_performers = [
            {'agent_id': row[0], 'name': row[1], 'team': row[2], 'score': float(row[3] or 0), 'calls': row[4]}
            for row in pg_manager.cursor.fetchall()
        ]
        
        # Bottom performers (needs coaching)
        pg_manager.cursor.execute('''
            SELECT a.agent_id, a.agent_name, a.team, a.average_score, a.calls_below_60
            FROM agents a
            WHERE a.total_calls > 0
            ORDER BY a.average_score ASC
            LIMIT 5
        ''')
        needs_coaching = [
            {'agent_id': row[0], 'name': row[1], 'team': row[2], 'score': float(row[3] or 0), 'low_calls': row[4]}
            for row in pg_manager.cursor.fetchall()
        ]
        
        # Most common missing elements
        pg_manager.cursor.execute('''
            SELECT element_description, COUNT(*) as count
            FROM missing_elements
            GROUP BY element_description
            ORDER BY count DESC
            LIMIT 5
        ''')
        common_issues = [
            {'element': row[0], 'count': row[1]}
            for row in pg_manager.cursor.fetchall()
        ]
        
        pg_manager.close()
        
        return jsonify({
            'totalCalls': total_calls,
            'totalAgents': total_agents,
            'avgScore': round(float(avg_score), 1),
            'topPerformer': top_performer,
            'scoreDistribution': score_distribution,
            'teamPerformance': team_performance,
            'topPerformers': top_performers,
            'needsCoaching': needs_coaching,
            'commonIssues': common_issues
        })
        
    except Exception as e:
        pg_manager.close()
        return jsonify({'error': str(e)}), 500

@app.route('/api/export_data', methods=['GET'])
def export_data():
    """Export all calls data to CSV"""
    pg_manager = PostgreSQLManager()
    if not pg_manager.connect():
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        import csv
        from io import StringIO
        
        pg_manager.cursor.execute('''
            SELECT c.call_id, c.agent_id, a.agent_name, a.team, c.call_date, 
                   c.overall_score, c.script_adherence_score
            FROM calls c
            LEFT JOIN agents a ON c.agent_id = a.agent_id
            ORDER BY c.call_date DESC
        ''')
        
        rows = pg_manager.cursor.fetchall()
        
        # Create CSV
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(['Call ID', 'Agent ID', 'Agent Name', 'Team', 'Date', 'Overall Score', 'Script Score'])
        writer.writerows(rows)
        
        pg_manager.close()
        
        from flask import Response
        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': 'attachment; filename=calls_export.csv'}
        )
        
    except Exception as e:
        pg_manager.close()
        return jsonify({'error': str(e)}), 500

@app.route('/api/agents', methods=['GET'])
def get_agents():
    """Get all agents"""
    pg_manager = PostgreSQLManager()
    if not pg_manager.connect():
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        pg_manager.cursor.execute('''
            SELECT agent_id, agent_name, team, total_calls, average_score, 
                   calls_above_80, calls_below_60
            FROM agents
            ORDER BY agent_name
        ''')
        
        agents = [
            {
                'agent_id': row[0],
                'agent_name': row[1],
                'team': row[2],
                'total_calls': row[3],
                'average_score': float(row[4] or 0),
                'calls_above_80': row[5],
                'calls_below_60': row[6]
            }
            for row in pg_manager.cursor.fetchall()
        ]
        
        pg_manager.close()
        return jsonify(agents)
        
    except Exception as e:
        pg_manager.close()
        return jsonify({'error': str(e)}), 500

@app.route('/api/agents', methods=['POST'])
def add_agent():
    """Add new agent"""
    pg_manager = PostgreSQLManager()
    if not pg_manager.connect():
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        data = request.json
        agent_id = data.get('agent_id')
        agent_name = data.get('agent_name')
        team = data.get('team', 'General')
        
        if not agent_id or not agent_name:
            return jsonify({'error': 'Agent ID and name required'}), 400
        
        pg_manager.cursor.execute('''
            INSERT INTO agents (agent_id, agent_name, team, total_calls, average_score, 
                                calls_above_80, calls_below_60)
            VALUES (%s, %s, %s, 0, 0, 0, 0)
        ''', (agent_id, agent_name, team))
        
        pg_manager.connection.commit()
        pg_manager.close()
        
        return jsonify({'success': True, 'message': 'Agent added successfully'})
        
    except Exception as e:
        pg_manager.close()
        return jsonify({'error': str(e)}), 500

@app.route('/api/agents/<agent_id>', methods=['DELETE'])
def delete_agent(agent_id):
    """Delete agent"""
    pg_manager = PostgreSQLManager()
    if not pg_manager.connect():
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        pg_manager.cursor.execute('DELETE FROM agents WHERE agent_id = %s', (agent_id,))
        pg_manager.connection.commit()
        pg_manager.close()
        
        return jsonify({'success': True, 'message': 'Agent deleted successfully'})
        
    except Exception as e:
        pg_manager.close()
        return jsonify({'error': str(e)}), 500

@app.route('/api/system_stats', methods=['GET'])
def get_system_stats():
    """Get system statistics for admin panel"""
    pg_manager = PostgreSQLManager()
    mongo_manager = MongoDBManager()
    
    if not pg_manager.connect():
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        # PostgreSQL stats
        pg_manager.cursor.execute('SELECT COUNT(*) FROM calls')
        total_calls = pg_manager.cursor.fetchone()[0]
        
        pg_manager.cursor.execute('SELECT COUNT(*) FROM agents')
        total_agents = pg_manager.cursor.fetchone()[0]
        
        # MongoDB stats
        total_transcripts = mongo_manager.db.transcripts.count_documents({})
        total_reports = mongo_manager.db.reports.count_documents({})
        
        # Disk usage (approximate)
        import os
        upload_folder = app.config['UPLOAD_FOLDER']
        total_size = 0
        if os.path.exists(upload_folder):
            for dirpath, dirnames, filenames in os.walk(upload_folder):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    if os.path.exists(fp):
                        total_size += os.path.getsize(fp)
        
        disk_usage_mb = round(total_size / (1024 * 1024), 2)
        
        pg_manager.close()
        mongo_manager.close()
        
        return jsonify({
            'total_calls': total_calls,
            'total_agents': total_agents,
            'total_transcripts': total_transcripts,
            'total_reports': total_reports,
            'disk_usage_mb': disk_usage_mb
        })
        
    except Exception as e:
        pg_manager.close()
        mongo_manager.close()
        return jsonify({'error': str(e)}), 500

@app.route('/agent/<agent_id>')
def agent_reports(agent_id):
    pg_manager = PostgreSQLManager()
    mongo_manager = MongoDBManager()
    
    if not pg_manager.connect():
        return "Database connection failed", 500
    
    try:
        # Get agent info
        pg_manager.cursor.execute('''
            SELECT agent_name, team, total_calls, average_score, calls_above_80, calls_below_60
            FROM agents WHERE agent_id = %s
        ''', (agent_id,))
        agent_row = pg_manager.cursor.fetchone()
        
        if not agent_row:
            return "Agent not found", 404
        
        agent_info = {
            'agent_id': agent_id,
            'agent_name': agent_row[0],
            'team': agent_row[1],
            'total_calls': agent_row[2],
            'average_score': float(agent_row[3] or 0),
            'calls_above_80': agent_row[4],
            'calls_below_60': agent_row[5]
        }
        
        # Get all calls for this agent
        pg_manager.cursor.execute('''
            SELECT c.call_id, c.date, c.time, c.duration, s.overall_score, s.overall_rating
            FROM calls c
            JOIN scores s ON c.call_id = s.call_id
            WHERE c.agent_id = %s
            ORDER BY c.date DESC, c.time DESC
        ''', (agent_id,))
        
        calls = []
        for row in pg_manager.cursor.fetchall():
            calls.append({
                'call_id': row[0],
                'date': str(row[1]),
                'time': str(row[2]),
                'duration': row[3],
                'score': float(row[4]),
                'rating': row[5]
            })
        
        pg_manager.close()
        
        return render_template('agent_reports.html', agent=agent_info, calls=calls)
        
    except Exception as e:
        pg_manager.close()
        return f"Error: {str(e)}", 500

@app.route('/api/team_stats/<team>')
def team_stats(team):
    pg_manager = PostgreSQLManager()
    
    if pg_manager.connect():
        stats = pg_manager.get_team_stats(team)
        pg_manager.close()
        
        return jsonify({
            'team': team,
            'stats': stats
        })
    
    return jsonify({'error': 'Database connection failed'}), 500

def get_audio_duration(filepath):
    try:
        import librosa
        y, sr = librosa.load(filepath, sr=None)
        duration = len(y) / sr
        return int(duration)
    except:
        return 300

def format_duration(seconds):
    minutes = seconds // 60
    secs = seconds % 60
    return f"{minutes}:{secs:02d}"

if __name__ == '__main__':
    print("\n" + "="*60)
    print(" "*15 + "AI CALL ANALYSIS SYSTEM")
    print("="*60 + "\n")
    
    print("Initializing databases...")
    from database import initialize_databases
    initialize_databases()
    
    print("\nStarting Flask server...")
    print("Access the application at: http://localhost:5000\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
