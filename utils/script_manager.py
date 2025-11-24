import os
import json
from openai import OpenAI
from datetime import datetime

OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY')
GROQ_API_KEY = os.getenv('GROQ_API_KEY')
    
SCRIPTS_FOLDER = 'custom_scripts'
os.makedirs(SCRIPTS_FOLDER, exist_ok=True)

def parse_script_with_ai(script_text, script_name, script_type):
    """
    Use AI to parse a natural language script into structured elements.
    Uses Groq (primary) with OpenRouter as fallback.
    """
    
    if not OPENROUTER_API_KEY and not GROQ_API_KEY:
        raise Exception("No LLM API keys configured. Set OPENROUTER_API_KEY or GROQ_API_KEY environment variable.")
    
    prompt = f"""You are a call center script analyzer. Parse this script into key elements.

IMPORTANT RULES:
1. Each element weight must be between 2 and 10 points
2. Total points should sum to approximately 100
3. Identify 10-15 distinct elements
4. For each element, provide:
   - A short name (snake_case)
   - Description (what the agent should say/do)
   - Standard script (the exact sentence from the provided script)
   - Weight (2-10, based on importance)
   - Required (true/false)
   - Key phrases to detect (6-10 FLEXIBLE variations)

KEY PHRASE GENERATION RULES (CRITICAL):
- Create SHORT, FLEXIBLE phrases that will match natural speech variations
- Use partial phrases, not full sentences
- Include synonyms and informal alternatives
- Break long phrases into smaller chunks
- Remove filler words (like "I am", "we will", "you can")
- Focus on core keywords that agents might say differently
- Example: Instead of "I am calling to check in and offer help"
  Use: ["check in", "wanted to check", "calling to help", "offer help", "here to help", "touching base"]

Script Type: {script_type}
Script Name: {script_name}

Script Content:
{script_text}

Return ONLY valid JSON in this exact format:
{{
  "elements": [
    {{
      "name": "greeting_brand",
      "description": "Greets customer with brand name",
      "standard_script": "Thank you for calling City Clinic Mumbai.",
      "weight": 8,
      "required": true,
      "key_phrases": [
        "thank you for calling",
        "thanks for calling",
        "calling city clinic",
        "city clinic mumbai",
        "reached city clinic",
        "city clinic here"
      ]
    }}
  ]
}}

JSON:"""
    
    # Try Groq first (more reliable, 14400 requests/day)
    if GROQ_API_KEY:
        try:
            client = OpenAI(
                api_key=GROQ_API_KEY,
                base_url="https://api.groq.com/openai/v1"
            )
            
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You are a precise JSON generator. Return only valid JSON, no markdown or explanations."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=2048
            )
            
            response_text = response.choices[0].message.content.strip()
        except Exception as e:
            print(f"Groq failed: {e}. Trying OpenRouter...")
            if not OPENROUTER_API_KEY:
                raise Exception(f"Groq failed and no OpenRouter fallback: {str(e)}")
            response_text = None
    else:
        response_text = None
    
    # Fallback to OpenRouter if Groq failed or not configured
    if response_text is None and OPENROUTER_API_KEY:
        try:
            client = OpenAI(
                api_key=OPENROUTER_API_KEY,
                base_url="https://openrouter.ai/api/v1"
            )
            
            response = client.chat.completions.create(
                model="meta-llama/llama-3.2-3b-instruct:free",
                messages=[
                    {"role": "system", "content": "You are a precise JSON generator. Return only valid JSON, no markdown or explanations."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=2048
            )
            
            response_text = response.choices[0].message.content.strip()
        except Exception as e:
            raise Exception(f"Both Groq and OpenRouter failed: {str(e)}")
    
    try:
        
        # Clean markdown code blocks if present
        if response_text.startswith('```'):
            response_text = response_text.split('```')[1]
            if response_text.startswith('json'):
                response_text = response_text[4:]
            response_text = response_text.strip()
        
        parsed = json.loads(response_text)
        
        # Validate structure
        if 'elements' not in parsed:
            raise ValueError("Missing 'elements' key in AI response")
        
        elements = parsed['elements']
        
        # Validate weights and adjust if needed
        total_weight = sum(e.get('weight', 5) for e in elements)
        
        if total_weight > 110 or total_weight < 90:
            # Normalize to 100
            scale_factor = 100 / total_weight
            for elem in elements:
                original_weight = elem.get('weight', 5)
                new_weight = round(original_weight * scale_factor)
                elem['weight'] = max(2, min(10, new_weight))  # Clamp between 2-10
        
        # Ensure each weight is within bounds
        for elem in elements:
            if elem['weight'] > 10:
                elem['weight'] = 10
            elif elem['weight'] < 2:
                elem['weight'] = 2
        
        return elements
        
    except json.JSONDecodeError as e:
        raise Exception(f"AI returned invalid JSON: {str(e)}")
    except Exception as e:
        raise Exception(f"AI parsing failed: {str(e)}")


def save_custom_script(script_name, script_type, script_text, elements):
    """
    Save custom script configuration to file.
    """
    
    script_id = f"{script_type.lower().replace(' ', '_').replace('/', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    script_config = {
        'script_id': script_id,
        'script_name': script_name,
        'script_type': script_type,
        'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'original_script': script_text,
        'elements': {}
    }
    
    for elem in elements:
        elem_name = elem['name']
        script_config['elements'][elem_name] = {
            'weight': elem['weight'],
            'required': elem.get('required', True),
            'description': elem['description'],
            'standard_script': elem.get('standard_script', ''),
            'must_include_any': elem.get('key_phrases', [])
        }
    
    filename = f"{script_id}.json"
    filepath = os.path.join(SCRIPTS_FOLDER, filename)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(script_config, f, indent=2, ensure_ascii=False)
    
    return script_id, filepath


def load_custom_script(script_id):
    """
    Load a custom script configuration.
    """
    filepath = os.path.join(SCRIPTS_FOLDER, f"{script_id}.json")
    
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Script {script_id} not found")
    
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def list_custom_scripts():
    """
    List all available custom scripts.
    """
    scripts = []
    
    if not os.path.exists(SCRIPTS_FOLDER):
        return scripts
    
    for filename in os.listdir(SCRIPTS_FOLDER):
        if filename.endswith('.json'):
            filepath = os.path.join(SCRIPTS_FOLDER, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    scripts.append({
                        'script_id': config['script_id'],
                        'script_name': config['script_name'],
                        'script_type': config['script_type'],
                        'created_at': config['created_at'],
                        'elements_count': len(config['elements'])
                    })
            except:
                continue
    
    return sorted(scripts, key=lambda x: x['created_at'], reverse=True)


def delete_custom_script(script_id):
    """
    Delete a custom script.
    """
    filepath = os.path.join(SCRIPTS_FOLDER, f"{script_id}.json")
    
    if os.path.exists(filepath):
        os.remove(filepath)
        return True
    return False
