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

OFFICIAL_SCRIPT = {
    "greeting_brand": {
        "weight": 9,
        "required": True,
        "description": "Brand identification - City Clinic Mumbai",
        "standard_script": "Thank you for calling City Clinic Mumbai.",
        "must_include_all": [
            "city clinic",
            "mumbai"
        ],
        "acceptable_variations": [
            "thank you for calling city clinic mumbai",
            "city clinic mumbai branch",
            "thanks for calling city clinic bombay"
        ]
    },
    
    "agent_introduction": {
        "weight": 7,
        "required": True,
        "description": "Agent introduces themselves",
        "standard_script": "This is [Agent Name] speaking.",
        "must_include_any": [
            "this is",
            "my name is",
            "speaking"
        ]
    },
    
    "offer_assistance": {
        "weight": 7,
        "required": True,
        "description": "Offers help to customer",
        "standard_script": "How may I assist you today?",
        "must_include_any": [
            "how may i assist you",
            "how can i help you",
            "how may i help you",
            "what can i do for you",
            "can i help you",
            "how can i assist",
            "what brings you",
            "how may i be of assistance",
            "is there anything i can help",
            "what can i help you with",
            "how may i support you",
            "what seems to be the"
        ]
    },
    
    "collect_full_name": {
        "weight": 8,
        "required": True,
        "description": "Asks for patient's full name",
        "standard_script": "May I have your full name, please?",
        "must_include_any": [
            "may i have your full name",
            "can i have your name",
            "may i know your name",
            "your full name please",
            "could you tell me your name",
            "what is your name",
            "can you provide your name",
            "may i get your name",
            "your name please",
            "can i know your name",
            "could you share your",
            "share your full name"
        ]
    },
    
    "collect_age": {
        "weight": 6,
        "required": True,
        "description": "Asks for patient's age",
        "standard_script": "May I know your age?",
        "must_include_any": [
            "may i know your age",
            "can i know your age",
            "how old are you",
            "what is your age",
            "could you tell me your age",
            "can you share your age",
            "may i have your age",
            "your age please"
        ]
    },
    
    "first_visit_check": {
        "weight": 5,
        "required": True,
        "description": "Checks if first visit",
        "standard_script": "Is this your first visit to City Clinic?",
        "must_include_any": [
            "first visit",
            "visited before",
            "been here before",
            "first time",
            "new patient",
            "existing patient",
            "visited us before",
            "come here before",
            "visiting for the first time",
            "been to city clinic"
        ]
    },
    
    "pain_details_inquiry": {
        "weight": 9,
        "required": True,
        "description": "Asks about pain details (duration, severity, impact)",
        "standard_script": "Can you tell me more about your pain? How long has it been, and on a scale of 1 to 10, how severe is it? Has it affected your daily routine?",
        "must_include_any": [
            "tell me about your",
            "how long has it been",
            "scale of 1 to 10",
            "how severe",
            "affected your daily routine",
            "describe the pain",
            "when did it start",
            "how bad is the pain",
            "pain level",
            "how long have you",
            "impacting your daily",
            "rate the pain"
        ]
    },
    
    "screening_explanation": {
        "weight": 10,
        "required": True,
        "description": "Explains screening process (posture analysis, mobility assessment)",
        "standard_script": "Our screening involves a detailed posture analysis and mobility assessment to understand your condition better.",
        "must_include_all": [
            "screening",
            "posture analysis",
            "mobility assessment"
        ],
        "acceptable_variations": [
            "our screening involves a detailed posture analysis mobility assessment",
            "screening includes posture analysis and mobility assessment",
            "we do posture analysis mobility assessment during screening"
        ]
    },
    
    "appointment_scheduling": {
        "weight": 8,
        "required": True,
        "description": "Schedules appointment with specific time",
        "standard_script": "Let me schedule an appointment for you. We have a slot available tomorrow at [time]. Does that work for you?",
        "must_include_any": [
            "schedule an appointment",
            "book an appointment",
            "slot tomorrow",
            "appointment for tomorrow",
            "available slot",
            "fix an appointment",
            "set up an appointment",
            "appointment at",
            "slot at",
            "available tomorrow"
        ]
    },
    
    "contact_confirmation": {
        "weight": 7,
        "required": True,
        "description": "Confirms mobile number",
        "standard_script": "May I confirm your mobile number for our records?",
        "must_include_any": [
            "confirm your mobile number",
            "can i confirm your number",
            "your contact number",
            "verify your number",
            "your phone number",
            "may i confirm your mobile",
            "is this the right number",
            "your mobile number is"
        ]
    },
    
    "whatsapp_check": {
        "weight": 4,
        "required": False,
        "description": "Asks about WhatsApp availability",
        "standard_script": "Is this number on WhatsApp? We can send you the appointment details there.",
        "must_include_any": [
            "whatsapp",
            "use whatsapp",
            "send you on whatsapp",
            "share on whatsapp",
            "whatsapp number",
            "same number for whatsapp"
        ]
    },
    
    "fee_disclosure": {
        "weight": 6,
        "required": True,
        "description": "Discloses consultation fee",
        "standard_script": "The consultation fee is 100 rupees, payable at the clinic.",
        "must_include_any": [
            "consultation fee",
            "fee for",
            "100 rupees",
            "payable at the clinic",
            "charges are",
            "cost is",
            "fee is",
            "consultation charges",
            "screening fee",
            "amount is"
        ]
    },
    
    "closing_thanks": {
        "weight": 7,
        "required": True,
        "description": "Thanks customer and closes professionally",
        "standard_script": "Thank you for choosing City Clinic Mumbai. Looking forward to seeing you tomorrow. Have a great day!",
        "must_include_any": [
            "thank you for choosing city clinic",
            "thank you for calling",
            "if you have any questions",
            "thanks for calling",
            "thank you for contacting",
            "we appreciate your call",
            "looking forward to seeing you",
            "see you tomorrow",
            "have a great day",
            "take care"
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
            chunk = ' '.join(words[i:i + phrase_len + 3])
            
            similarity = fuzz.partial_ratio(phrase.lower(), chunk)
            if similarity >= threshold:
                return True, chunk[:50], similarity
    
    return False, None, 0

def llm_verify(transcript, element_description, must_include):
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

def analyze_script_adherence(full_transcript):
    
    print("\n" + "="*80)
    print(" SCRIPT ADHERENCE ANALYSIS - PHASE 1 (Exact + Fuzzy) ".center(80))
    print("="*80)
    
    transcript_lower = full_transcript.lower()
    
    total_points_earned = 0
    total_points_possible = sum(element['weight'] for element in OFFICIAL_SCRIPT.values())
    
    breakdown = {}
    elements_found = 0
    elements_required = sum(1 for e in OFFICIAL_SCRIPT.values() if e['required'])
    missing_elements = []
    
    for element_name, element_config in OFFICIAL_SCRIPT.items():
        
        print(f"\n📋 Checking: {element_config['description']}")
        
        element_result = {
            "description": element_config['description'],
            "required": element_config['required'],
            "weight": element_config['weight'],
            "found": False,
            "method": None,
            "points_earned": 0,
            "matched_text": None
        }
        
        if 'must_include_all' in element_config:
            phrases_to_check = element_config['must_include_all']
            all_must_match = True
        else:
            phrases_to_check = element_config.get('must_include_any', [])
            all_must_match = False
        
        if 'acceptable_variations' in element_config:
            phrases_to_check.extend(element_config['acceptable_variations'])
        
        if all_must_match:
            all_found = all(phrase.lower() in transcript_lower for phrase in phrases_to_check)
            if all_found:
                element_result['found'] = True
                element_result['method'] = 'exact_match_all'
                element_result['points_earned'] = element_config['weight']
                element_result['matched_text'] = f"All required: {', '.join(phrases_to_check)}"
                total_points_earned += element_config['weight']
                elements_found += 1
                print(f"   EXACT MATCH (all required phrases found)")
                breakdown[element_name] = element_result
                continue
        else:
            found, matched = exact_match(transcript_lower, phrases_to_check)
            if found:
                element_result['found'] = True
                element_result['method'] = 'exact_match'
                element_result['points_earned'] = element_config['weight']
                element_result['matched_text'] = matched
                total_points_earned += element_config['weight']
                elements_found += 1
                print(f"   EXACT MATCH: '{matched}'")
                breakdown[element_name] = element_result
                continue
        
        found, matched, similarity = fuzzy_match(transcript_lower, phrases_to_check, threshold=85)
        if found:
            points = element_config['weight'] * 0.9
            element_result['found'] = True
            element_result['method'] = f'fuzzy_match_{similarity}%'
            element_result['points_earned'] = round(points, 1)
            element_result['matched_text'] = matched
            total_points_earned += points
            elements_found += 1
            print(f"   FUZZY MATCH ({similarity}%): '{matched}'")
            breakdown[element_name] = element_result
            continue
        
        element_result['found'] = False
        element_result['method'] = 'not_found_phase1'
        element_result['points_earned'] = 0
        element_result['matched_text'] = None
        print(f"   NOT FOUND (Phase 1) - Missing: {', '.join(phrases_to_check[:3])}")
        breakdown[element_name] = element_result
        
        missing_elements.append({
            'name': element_name,
            'config': element_config,
            'phrases': phrases_to_check
        })
    
    phase1_score = (total_points_earned / total_points_possible) * 100
    
    print("\n" + "="*80)
    print(f" PHASE 1 COMPLETE: {phase1_score:.1f}/100 ".center(80))
    print(f" Elements Found: {elements_found}/{elements_required} | Missing: {len(missing_elements)} ".center(80))
    print("="*80)
    
    llm_used = False
    llm_calls_made = 0
    
    if phase1_score < LLM_VERIFICATION_THRESHOLD and LLM_AVAILABLE and missing_elements:
        llm_used = True
        print("\n" + "="*80)
        print(f" Score below {LLM_VERIFICATION_THRESHOLD}% - Running PHASE 2 (LLM Verification) ".center(80))
        print("="*80)
        
        llm_recovered_points = 0
        llm_recovered_elements = 0
        
        for missing in missing_elements:
            element_name = missing['name']
            element_config = missing['config']
            phrases_to_check = missing['phrases']
            
            print(f"\nLLM Verification: {element_config['description']}")
            
            llm_calls_made += 1
            verified, llm_response = llm_verify(
                full_transcript,
                element_config['description'],
                phrases_to_check
            )
            
            if verified:
                points = element_config['weight'] * 0.8
                llm_recovered_points += points
                llm_recovered_elements += 1
                total_points_earned += points
                elements_found += 1
                
                breakdown[element_name]['found'] = True
                breakdown[element_name]['method'] = 'llm_verified'
                breakdown[element_name]['points_earned'] = round(points, 1)
                breakdown[element_name]['matched_text'] = f"LLM verified: {llm_response}"
                
                print(f"   LLM VERIFIED: {llm_response} -> +{points:.1f} points")
            else:
                print(f"   LLM CONFIRMED MISSING: {llm_response}")
        
        print("\n" + "="*80)
        print(f" PHASE 2 COMPLETE ".center(80))
        print(f" LLM Recovered: {llm_recovered_elements} elements, +{llm_recovered_points:.1f} points ".center(80))
        print("="*80)
    
    elif phase1_score < LLM_VERIFICATION_THRESHOLD and not LLM_AVAILABLE:
        print(f"\nScore below {LLM_VERIFICATION_THRESHOLD}% but LLM not available - skipping Phase 2")
        print("   To enable LLM verification, set GROQ_API_KEY environment variable")
    
    elif phase1_score >= LLM_VERIFICATION_THRESHOLD:
        print(f"\nScore {phase1_score:.1f}% meets threshold ({LLM_VERIFICATION_THRESHOLD}%) - LLM verification not needed")
    
    final_score = (total_points_earned / total_points_possible) * 100
    
    if final_score >= 90:
        rating = "Excellent"
        verdict = "Agent followed script perfectly"
    elif final_score >= 80:
        rating = "Very Good"
        verdict = "Agent covered most required elements"
    elif final_score >= 70:
        rating = "Good"
        verdict = "Agent covered key elements but missed some"
    elif final_score >= 60:
        rating = "Satisfactory"
        verdict = "Agent needs improvement on several elements"
    else:
        rating = "Needs Improvement"
        verdict = "Agent missed critical script elements"
    
    print("\n" + "="*80)
    print(f" FINAL SCORE: {final_score:.1f}/100 ({rating}) ".center(80))
    print(f" Elements Found: {elements_found}/{elements_required} required ".center(80))
    print("="*80 + "\n")
    
    missing_details = []
    for elem in breakdown:
        if not breakdown[elem]['found'] and breakdown[elem]['required']:
            missing_details.append({
                'description': breakdown[elem]['description'],
                'weight': breakdown[elem]['weight']
            })
    
    print(f"DEBUG: Total breakdown elements: {len(breakdown)}")
    print(f"DEBUG: missing_details created: {missing_details}")
    
    return {
        "score": round(final_score, 1),
        "rating": rating,
        "verdict": verdict,
        "points_earned": round(total_points_earned, 1),
        "points_possible": total_points_possible,
        "elements_found": elements_found,
        "elements_required": elements_required,
        "breakdown": breakdown,
        "missing_elements": missing_details,
        "pass_threshold": 60,
        "passed": final_score >= 60,
        "llm_used": llm_used,
        "llm_calls_made": llm_calls_made
    }

def analyze_script_adherence_simple(transcript):
    result = analyze_script_adherence(transcript)
    
    return {
        "score": result['score'],
        "rating": result['rating'],
        "strengths": [
            elem['description'] 
            for elem in result['breakdown'].values() 
            if elem['found']
        ],
        "weaknesses": [
            elem['description'] 
            for elem in result['breakdown'].values() 
            if not elem['found'] and elem['required']
        ],
        "detailed_breakdown": result['breakdown'],
        "missing_elements": result['missing_elements'],
        "llm_used": result['llm_used'],
        "llm_calls_made": result['llm_calls_made']
    }
