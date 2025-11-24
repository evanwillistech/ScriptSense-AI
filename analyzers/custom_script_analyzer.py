import re
from rapidfuzz import fuzz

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

def analyze_custom_script(full_transcript, script_config):
    """
    Analyze transcript against a custom script configuration.
    """
    
    print("\n" + "="*80)
    print(f" ANALYZING: {script_config['script_name']} ".center(80))
    print("="*80)
    
    transcript_lower = full_transcript.lower()
    
    elements = script_config['elements']
    total_points_possible = sum(elem['weight'] for elem in elements.values())
    
    total_points_earned = 0
    breakdown = {}
    elements_found = 0
    elements_required = sum(1 for e in elements.values() if e.get('required', True))
    missing_elements = []
    
    for element_name, element_config in elements.items():
        
        print(f"\n📋 Checking: {element_config['description']}")
        
        found = False
        match_method = None
        matched_phrase = None
        
        # Try exact match
        if 'must_include_any' in element_config:
            exact_found, phrase = exact_match(transcript_lower, element_config['must_include_any'])
            if exact_found:
                found = True
                match_method = "Exact match"
                matched_phrase = phrase
        
        # Try fuzzy match
        if not found and 'must_include_any' in element_config:
            fuzzy_found, phrase = fuzzy_match(transcript_lower, element_config['must_include_any'], threshold=85)
            if fuzzy_found:
                found = True
                match_method = "Fuzzy match (85%)"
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
        'llm_used': False,
        'llm_calls_made': 0
    }
