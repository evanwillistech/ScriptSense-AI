import psycopg2
from pymongo import MongoClient
from datetime import datetime

class DatabaseConfig:
    POSTGRESQL_CONFIG = {
        'host': 'localhost',
        'port': 5432,
        'database': 'call_analysis_db',
        'user': 'postgres',
        'password': 'khan@240405'
    }
    
    MONGODB_CONFIG = {
        'host': 'localhost',
        'port': 27017,
        'database': 'call_analysis_db'
    }

class PostgreSQLManager:
    def __init__(self):
        self.conn = None
        self.cursor = None
    
    def connect(self):
        try:
            self.conn = psycopg2.connect(**DatabaseConfig.POSTGRESQL_CONFIG)
            self.cursor = self.conn.cursor()
            print("✓ Connected to PostgreSQL")
            return True
        except Exception as e:
            print(f"✗ PostgreSQL connection failed: {e}")
            return False
    
    def create_tables(self):
        try:
            # Check if tables already exist
            self.cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_name = 'calls'
                )
            """)
            tables_exist = self.cursor.fetchone()[0]
            
            if tables_exist:
                print("✓ Tables already exist, skipping creation")
                return True
            
            # Create calls table
            self.cursor.execute('''
                CREATE TABLE calls (
                    call_id VARCHAR(50) PRIMARY KEY,
                    date DATE NOT NULL,
                    time TIME NOT NULL,
                    agent_id VARCHAR(50) NOT NULL,
                    agent_name VARCHAR(100) NOT NULL,
                    team VARCHAR(100) NOT NULL,
                    duration VARCHAR(20),
                    word_count INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create scores table - ONLY script adherence
            self.cursor.execute('''
                CREATE TABLE scores (
                    id SERIAL PRIMARY KEY,
                    call_id VARCHAR(50) REFERENCES calls(call_id) ON DELETE CASCADE,
                    script_adherence_score DECIMAL(5,2) NOT NULL,
                    script_adherence_rating VARCHAR(20),
                    elements_found INTEGER,
                    elements_required INTEGER,
                    points_earned DECIMAL(5,2),
                    points_possible INTEGER,
                    llm_used BOOLEAN DEFAULT FALSE,
                    llm_calls_made INTEGER DEFAULT 0,
                    overall_score DECIMAL(5,2) NOT NULL,
                    overall_rating VARCHAR(20),
                    percentile_rank INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create agents table
            self.cursor.execute('''
                CREATE TABLE agents (
                    agent_id VARCHAR(50) PRIMARY KEY,
                    agent_name VARCHAR(100) NOT NULL,
                    team VARCHAR(100) NOT NULL,
                    total_calls INTEGER DEFAULT 0,
                    average_score DECIMAL(5,2),
                    calls_above_80 INTEGER DEFAULT 0,
                    calls_below_60 INTEGER DEFAULT 0,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create issues table - for missing script elements
            self.cursor.execute('''
                CREATE TABLE issues (
                    id SERIAL PRIMARY KEY,
                    call_id VARCHAR(50) REFERENCES calls(call_id) ON DELETE CASCADE,
                    severity VARCHAR(20),
                    issue_description TEXT,
                    element_weight INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create missing_elements table - track common failures
            self.cursor.execute('''
                CREATE TABLE missing_elements (
                    id SERIAL PRIMARY KEY,
                    call_id VARCHAR(50) REFERENCES calls(call_id) ON DELETE CASCADE,
                    element_name VARCHAR(100),
                    element_description TEXT,
                    weight INTEGER,
                    severity VARCHAR(20),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            self.conn.commit()
            print("✓ PostgreSQL tables created successfully")
            return True
        except Exception as e:
            print(f"✗ Table creation failed: {e}")
            self.conn.rollback()
            return False
    
    def insert_call(self, call_data):
        try:
            self.cursor.execute('''
                INSERT INTO calls (call_id, date, time, agent_id, agent_name, team, duration, word_count)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (call_id) DO UPDATE SET
                    date = EXCLUDED.date,
                    time = EXCLUDED.time,
                    agent_id = EXCLUDED.agent_id,
                    agent_name = EXCLUDED.agent_name,
                    team = EXCLUDED.team,
                    duration = EXCLUDED.duration,
                    word_count = EXCLUDED.word_count
            ''', (
                call_data['call_id'],
                call_data['date'],
                call_data['time'],
                call_data['agent_id'],
                call_data['agent_name'],
                call_data['team'],
                call_data.get('duration'),
                call_data.get('word_count', 0)
            ))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"✗ Insert call failed: {e}")
            self.conn.rollback()
            return False
    
    def insert_scores(self, call_id, script_result, overall_score, overall_rating, percentile_rank):
        try:
            # Get elements_found and elements_required from breakdown
            breakdown = script_result.get('detailed_breakdown', {})
            elements_found = 0
            elements_required = 0
            
            for elem_name, elem_data in breakdown.items():
                if elem_data.get('required', False):
                    elements_required += 1
                    if elem_data.get('found', False):
                        elements_found += 1
            
            # Calculate points from breakdown
            points_earned = sum(elem.get('points_earned', 0) for elem in breakdown.values())
            points_possible = sum(elem.get('weight', 0) for elem in breakdown.values())
            
            self.cursor.execute('''
                INSERT INTO scores (
                    call_id, script_adherence_score, script_adherence_rating,
                    elements_found, elements_required, points_earned, points_possible,
                    llm_used, llm_calls_made, overall_score, overall_rating, percentile_rank
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ''', (
                call_id,
                script_result['score'],
                script_result['rating'],
                elements_found,
                elements_required,
                points_earned,
                points_possible,
                script_result.get('llm_used', False),
                script_result.get('llm_calls_made', 0),
                overall_score,
                overall_rating,
                percentile_rank
            ))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"✗ Insert scores failed: {e}")
            self.conn.rollback()
            return False
    
    def insert_issue(self, issue_data):
        try:
            self.cursor.execute('''
                INSERT INTO issues (call_id, severity, issue_description, element_weight)
                VALUES (%s, %s, %s, %s)
            ''', (
                issue_data['call_id'],
                issue_data['severity'],
                issue_data['issue_description'],
                issue_data.get('element_weight', 0)
            ))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"✗ Insert issue failed: {e}")
            self.conn.rollback()
            return False
    
    def insert_missing_element(self, call_id, element):
        try:
            self.cursor.execute('''
                INSERT INTO missing_elements (call_id, element_name, element_description, weight, severity)
                VALUES (%s, %s, %s, %s, %s)
            ''', (
                call_id,
                element.get('name', ''),
                element.get('description', ''),
                element.get('weight', 0),
                'High' if element.get('weight', 0) >= 15 else 'Medium'
            ))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"✗ Insert missing element failed: {e}")
            self.conn.rollback()
            return False
    
    def update_agent_stats(self, agent_id, agent_name, team, latest_score):
        try:
            # Check if agent exists
            self.cursor.execute('SELECT agent_id FROM agents WHERE agent_id = %s', (agent_id,))
            exists = self.cursor.fetchone()
            
            if exists:
                # Update existing agent
                self.cursor.execute('''
                    UPDATE agents 
                    SET total_calls = total_calls + 1,
                        average_score = (
                            SELECT AVG(s.overall_score) 
                            FROM calls c 
                            JOIN scores s ON c.call_id = s.call_id 
                            WHERE c.agent_id = %s
                        ),
                        calls_above_80 = (
                            SELECT COUNT(*) 
                            FROM calls c 
                            JOIN scores s ON c.call_id = s.call_id 
                            WHERE c.agent_id = %s AND s.overall_score >= 80
                        ),
                        calls_below_60 = (
                            SELECT COUNT(*) 
                            FROM calls c 
                            JOIN scores s ON c.call_id = s.call_id 
                            WHERE c.agent_id = %s AND s.overall_score < 60
                        ),
                        last_updated = CURRENT_TIMESTAMP
                    WHERE agent_id = %s
                ''', (agent_id, agent_id, agent_id, agent_id))
            else:
                # Insert new agent
                self.cursor.execute('''
                    INSERT INTO agents (agent_id, agent_name, team, total_calls, average_score, 
                                      calls_above_80, calls_below_60)
                    VALUES (%s, %s, %s, 1, %s, 
                           CASE WHEN %s >= 80 THEN 1 ELSE 0 END,
                           CASE WHEN %s < 60 THEN 1 ELSE 0 END)
                ''', (agent_id, agent_name, team, latest_score, latest_score, latest_score))
            
            self.conn.commit()
            return True
        except Exception as e:
            print(f"✗ Update agent stats failed: {e}")
            self.conn.rollback()
            return False
    
    def get_agent_stats(self, agent_id):
        try:
            self.cursor.execute('''
                SELECT AVG(s.overall_score), COUNT(c.call_id)
                FROM calls c
                JOIN scores s ON c.call_id = s.call_id
                WHERE c.agent_id = %s
            ''', (agent_id,))
            return self.cursor.fetchone()
        except Exception as e:
            print(f"✗ Get agent stats failed: {e}")
            return None, None
    
    def get_team_stats(self, team):
        try:
            self.cursor.execute('''
                SELECT 
                    c.agent_id,
                    c.agent_name,
                    AVG(s.overall_score) as avg_score,
                    COUNT(c.call_id) as total_calls
                FROM calls c
                JOIN scores s ON c.call_id = s.call_id
                WHERE c.team = %s
                GROUP BY c.agent_id, c.agent_name
                ORDER BY avg_score DESC
            ''', (team,))
            return self.cursor.fetchall()
        except Exception as e:
            print(f"✗ Get team stats failed: {e}")
            return []
    
    def close(self):
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        print("✓ PostgreSQL connection closed")

class MongoDBManager:
    def __init__(self):
        self.client = None
        self.db = None
    
    def connect(self):
        try:
            self.client = MongoClient(
                DatabaseConfig.MONGODB_CONFIG['host'],
                DatabaseConfig.MONGODB_CONFIG['port']
            )
            self.db = self.client[DatabaseConfig.MONGODB_CONFIG['database']]
            print("✓ Connected to MongoDB")
            return True
        except Exception as e:
            print(f"✗ MongoDB connection failed: {e}")
            return False
    
    def insert_transcript(self, call_id, transcript_data):
        try:
            collection = self.db.transcripts
            document = {
                'call_id': call_id,
                'full_text': transcript_data.get('full_text', ''),
                'word_count': transcript_data.get('word_count', 0),
                'language': transcript_data.get('language', 'en'),
                'created_at': datetime.now()
            }
            collection.insert_one(document)
            print(f"✓ Transcript saved for {call_id}")
            return True
        except Exception as e:
            print(f"✗ Insert transcript failed: {e}")
            return False
    
    def insert_detailed_report(self, call_id, report_data):
        try:
            collection = self.db.detailed_reports
            document = {
                'call_id': call_id,
                'metadata': report_data['metadata'],
                'transcript_info': report_data.get('transcript_info', {}),
                'script_adherence': report_data['script_adherence'],
                'overall_performance': report_data['overall_performance'],
                'issues': report_data.get('issues', []),
                'recommendations': report_data.get('recommendations', []),
                'positive_highlights': report_data.get('positive_highlights', []),
                'created_at': datetime.now()
            }
            collection.insert_one(document)
            print(f"✓ Detailed report saved for {call_id}")
            return True
        except Exception as e:
            print(f"✗ Insert report failed: {e}")
            return False
    
    def get_transcript(self, call_id):
        try:
            collection = self.db.transcripts
            return collection.find_one({'call_id': call_id})
        except Exception as e:
            print(f"✗ Get transcript failed: {e}")
            return None
    
    def get_detailed_report(self, call_id):
        try:
            collection = self.db.detailed_reports
            return collection.find_one({'call_id': call_id})
        except Exception as e:
            print(f"✗ Get report failed: {e}")
            return None
    
    def close(self):
        if self.client:
            self.client.close()
        print("✓ MongoDB connection closed")
