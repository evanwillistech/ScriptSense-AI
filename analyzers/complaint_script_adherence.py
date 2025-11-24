import re
from rapidfuzz import fuzz
import os
from openai import OpenAI

GROQ_API_KEY = os.getenv('GROQ_API_KEY')
OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY')

if GROQ_API_KEY or OPENROUTER_API_KEY:
    LLM_AVAILABLE = True
    if GROQ_API_KEY:
        print("Groq API configured for fallback verification (primary)")
    if OPENROUTER_API_KEY:
        print("OpenRouter API configured for fallback verification (backup)")
else:
    LLM_AVAILABLE = False
    print("No LLM API configured - will use exact + fuzzy matching only")

COMPLAINT_SCRIPT = {
    "greeting_introduction": {
        "weight": 9,
        "required": True,
        "description": "Greeting with brand and agent introduction",
        "standard_script": "Thank you for contacting City Clinic. My name is Riya. I'll be assisting you with your concern today.",
        "must_include_any": [
            "thank you for contacting city clinic",
            "thanks for calling city clinic",
            "thank you for calling city clinic"
        ],
        "acceptable_variations": [
            "thank you for contacting city clinic my name is",
            "thank you for contacting city clinic this is",
            "thanks for calling city clinic this is",
            "city clinic speaking my name is",
            "city clinic this is"
        ]
    },
    
    "empathy_acknowledgment": {
        "weight": 10,
        "required": True,
        "description": "Shows empathy and acknowledges the issue",
        "standard_script": "I'm really sorry to hear that you faced this issue. Let me look into it right away.",
        "must_include_any": [
            "sorry to hear",
            "i understand",
            "i apologize",
            "that must be frustrating",
            "i can understand",
            "let me look into",
            "let me check",
            "i'll help you with this"
        ]
    },
    
    "collect_customer_details": {
        "weight": 9,
        "required": True,
        "description": "Collects customer name and contact number",
        "standard_script": "Before I proceed, could you please confirm your full name and contact number registered with us?",
        "must_include_any": [
            "full name and",
            "your name and",
            "get your full name",
            "name and the mobile",
            "name and contact",
            "name and phone",
            "name and number"
        ]
    },
    
    "verify_details": {
        "weight": 7,
        "required": True,
        "description": "Thanks customer for verifying details",
        "standard_script": "Thank you for verifying your details.",
        "must_include_any": [
            "thank you for verifying",
            "thanks for confirming",
            "appreciate the details",
            "got it",
            "noted",
            "thank you for the information",
            "thank you,",
            "thanks,",
            "let me pull up your details"
        ]
    },
    
    "logging_complaint": {
        "weight": 9,
        "required": True,
        "description": "Informs about logging the complaint",
        "standard_script": "I'm logging your complaint into our system. Please give me a moment.",
        "must_include_any": [
            "logging your complaint",
            "log your complaint",
            "lodge your complaint",
            "love this complaint",
            "registering your complaint",
            "filing your complaint",
            "recording your complaint",
            "enter the details",
            "log this",
            "lodge this"
        ]
    },
    
    "complaint_confirmation": {
        "weight": 9,
        "required": True,
        "description": "Confirms complaint recorded and provides timeline",
        "standard_script": "Your complaint has been recorded successfully. You'll receive an update within 24 to 48 hours.",
        "must_include_all": [
            "complaint",
            "recorded"
        ],
        "must_include_any": [
            "24 to 48 hours",
            "within 2 days",
            "update within",
            "resolve within",
            "get back to you"
        ]
    },
    
    "additional_assistance": {
        "weight": 7,
        "required": True,
        "description": "Offers additional assistance",
        "standard_script": "Is there anything else I can assist you with today?",
        "must_include_any": [
            "anything else",
            "is there something else",
            "can i help you with anything else",
            "any other concern",
            "anything more",
            "further assistance"
        ]
    },
    
    "closing_thanks": {
        "weight": 7,
        "required": True,
        "description": "Professional closing with thanks",
        "standard_script": "Thank you for calling City Clinic. We appreciate your patience and understanding.",
        "must_include_any": [
            "thank you for calling",
            "thanks for contacting",
            "appreciate your patience",
            "appreciate your understanding",
            "thank you for reaching out",
            "we value your feedback"
        ]
    }
}

def exact_match(transcript_lower, phrases):
    for phrase in phrases:
        if phrase.lower() in transcript_lower:
            return True, phrase
    return False, None

def fuzzy_match(transcript_lower, phrases, threshold=85):
    words = transcript_lower.split()
    
    for phrase in phrases:
        phrase_words = phrase.lower().split()
        phrase_len = len(phrase_words)
        
        for i in range(len(words) - phrase_len + 1):
            window = ' '.join(words[i:i + phrase_len])
            similarity = fuzz.ratio(phrase.lower(), window)
            
            if similarity >= threshold:
                return True, window
    
    return False, None

def llm_verify_element(transcript, element_description, must_include):
    if not LLM_AVAILABLE:
        return False, "LLM not available"
    
    prompt = f"""Analyze if this conversation element was covered.

Element needed: {element_description}
Key terms: {', '.join(must_include)}

Conversation:
{transcript}

Was this element mentioned? Answer YES or NO only.

Answer:"""
    
    # Try Groq first
    if GROQ_API_KEY:
        try:
            client = OpenAI(
                api_key=GROQ_API_KEY,
                base_url="https://api.groq.com/openai/v1"
            )
            
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You are a precise analyzer. Answer only YES or NO."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0,
                max_tokens=10
            )
            
            answer = response.choices[0].message.content.strip().upper()
            verified = "YES" in answer
            
            return verified, answer
            
        except Exception as e:
            print(f"Groq verification failed: {e}")
            if not OPENROUTER_API_KEY:
                return False, str(e)
    
    # Fallback to OpenRouter if Groq failed or not configured
    if OPENROUTER_API_KEY:
        try:
            client = OpenAI(
                api_key=OPENROUTER_API_KEY,
                base_url="https://openrouter.ai/api/v1"
            )
            
            response = client.chat.completions.create(
                model="meta-llama/llama-3.2-3b-instruct:free",
                messages=[
                    {"role": "system", "content": "You are a precise analyzer. Answer only YES or NO."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0,
                max_tokens=10
            )
            
            answer = response.choices[0].message.content.strip().upper()
            verified = "YES" in answer
            
            print(f"  ℹ️  Using OpenRouter fallback")
            return verified, answer
            
        except Exception as e:
            print(f"Both Groq and OpenRouter failed: {e}")
            return False, str(e)
    
    return False, "No LLM available"

LLM_VERIFICATION_THRESHOLD = 80

def analyze_complaint_script_adherence(full_transcript):
    
    print("\n" + "="*80)
    print(" COMPLAINT SCRIPT ADHERENCE ANALYSIS - PHASE 1 (Exact + Fuzzy) ".center(80))
    print("="*80)
    
    transcript_lower = full_transcript.lower()
    
    total_points_earned = 0
    total_points_possible = sum(element['weight'] for element in COMPLAINT_SCRIPT.values())
    
    breakdown = {}
    elements_found = 0
    elements_required = sum(1 for e in COMPLAINT_SCRIPT.values() if e['required'])
    missing_elements = []
    
    for element_name, element_config in COMPLAINT_SCRIPT.items():
        
        print(f"\n📋 Checking: {element_config['description']}")
        
        found = False
        match_method = None
        matched_phrase = None
        
        if 'must_include_all' in element_config:
            all_found = all(term.lower() in transcript_lower for term in element_config['must_include_all'])
            if all_found:
                found = True
                match_method = "Exact (must_include_all)"
                matched_phrase = ', '.join(element_config['must_include_all'])
        
        if not found and 'must_include_any' in element_config:
            exact_found, phrase = exact_match(transcript_lower, element_config['must_include_any'])
            if exact_found:
                found = True
                match_method = "Exact match"
                matched_phrase = phrase
        
        if not found and 'acceptable_variations' in element_config:
            exact_found, phrase = exact_match(transcript_lower, element_config['acceptable_variations'])
            if exact_found:
                found = True
                match_method = "Exact (variation)"
                matched_phrase = phrase
        
        if not found and 'must_include_any' in element_config:
            fuzzy_found, phrase = fuzzy_match(transcript_lower, element_config['must_include_any'], threshold=85)
            if fuzzy_found:
                found = True
                match_method = "Fuzzy match (85%)"
                matched_phrase = phrase
        
        if not found and 'acceptable_variations' in element_config:
            fuzzy_found, phrase = fuzzy_match(transcript_lower, element_config['acceptable_variations'], threshold=85)
            if fuzzy_found:
                found = True
                match_method = "Fuzzy (variation, 85%)"
                matched_phrase = phrase
        
        if found:
            points = element_config['weight']
            total_points_earned += points
            elements_found += 1
            status = "FOUND"
            print(f"  {status} ({match_method})")
            print(f"  Matched: '{matched_phrase}'")
            print(f"  Points: +{points}")
        else:
            status = "MISSING"
            print(f"  {status}")
            print(f"  Expected: {element_config.get('standard_script', 'N/A')}")
            missing_elements.append({
                'name': element_name,
                'description': element_config['description'],
                'weight': element_config['weight']
            })
        
        breakdown[element_name] = {
            'found': found,
            'points': element_config['weight'] if found else 0,
            'method': match_method if found else None,
            'matched_phrase': matched_phrase if found else None
        }
    
    initial_score = (total_points_earned / total_points_possible) * 100
    
    print("\n" + "="*80)
    print(f" PHASE 1 RESULTS ".center(80))
    print("="*80)
    print(f"  Elements Found: {elements_found}/{elements_required}")
    print(f"  Points Earned: {total_points_earned}/{total_points_possible}")
    print(f"  Initial Score: {initial_score:.1f}%")
    
    llm_used = False
    llm_calls_made = 0
    
    if LLM_AVAILABLE and initial_score < LLM_VERIFICATION_THRESHOLD and len(missing_elements) > 0:
        print("\n" + "="*80)
        print(" PHASE 2: LLM VERIFICATION (Score below 80%) ".center(80))
        print("="*80)
        
        for missing in missing_elements[:]:
            element_name = missing['name']
            element_config = COMPLAINT_SCRIPT[element_name]
            
            print(f"\nLLM verifying: {element_config['description']}")
            
            must_include = element_config.get('must_include_any', []) or element_config.get('must_include_all', [])
            
            verified, llm_response = llm_verify_element(
                full_transcript,
                element_config['description'],
                must_include
            )
            
            llm_calls_made += 1
            llm_used = True
            
            if verified:
                points = element_config['weight']
                total_points_earned += points
                elements_found += 1
                
                breakdown[element_name]['found'] = True
                breakdown[element_name]['points'] = points
                breakdown[element_name]['method'] = 'LLM verification'
                breakdown[element_name]['matched_phrase'] = llm_response
                
                missing_elements.remove(missing)
                
                print(f"  LLM VERIFIED")
                print(f"  Points: +{points}")
            else:
                print(f"  LLM did not verify")
                print(f"  Reason: {llm_response}")
    
    final_score = (total_points_earned / total_points_possible) * 100
    
    if final_score >= 90:
        rating = "Excellent"
    elif final_score >= 80:
        rating = "Very Good"
    elif final_score >= 70:
        rating = "Good"
    elif final_score >= 60:
        rating = "Satisfactory"
    else:
        rating = "Needs Improvement"
    
    print("\n" + "="*80)
    print(" FINAL RESULTS ".center(80))
    print("="*80)
    print(f"  Final Score: {final_score:.1f}/100")
    print(f"  Rating: {rating}")
    print(f"  LLM Used: {'Yes' if llm_used else 'No'}")
    if llm_used:
        print(f"  LLM API Calls: {llm_calls_made}")
    print("="*80 + "\n")
    
    return {
        'score': round(final_score, 1),
        'rating': rating,
        'elements_found': elements_found,
        'elements_required': elements_required,
        'points_earned': total_points_earned,
        'points_possible': total_points_possible,
        'detailed_breakdown': breakdown,
        'missing_elements': missing_elements,
        'llm_used': llm_used,
        'llm_calls_made': llm_calls_made
    }

def analyze_complaint_script_adherence_simple(transcript):
    result = analyze_complaint_script_adherence(transcript)
    return {
        'score': result['score'],
        'rating': result['rating'],
        'detailed_breakdown': result['detailed_breakdown'],
        'missing_elements': result['missing_elements'],
        'llm_used': result['llm_used'],
        'llm_calls_made': result['llm_calls_made']
    }
