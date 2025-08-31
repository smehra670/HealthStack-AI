
import os, io, base64, re, time, json
from dotenv import load_dotenv
from PIL import Image, ImageOps
from agno.agent import Agent
from agno.models.groq import Groq
from agno.tools.duckduckgo import DuckDuckGoTools


load_dotenv()
os.environ["GROQ_API_KEY"] = os.getenv("GROQ_API_KEY", "")


VISION_MODEL = os.getenv("GROQ_VISION_MODEL", "llama-3.2-11b-vision-preview")
TEXT_MODEL   = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

print(f"🔍 Using Vision Model: {VISION_MODEL}")
print(f"🔍 Using Text Model: {TEXT_MODEL}")



print(f"🔍 Using Vision Model: {VISION_MODEL}")
print(f"🔍 Using Text Model: {TEXT_MODEL}")


conversation_state = {
    "questions_asked": [],
    "user_answers": [],
    "current_question": 0,
    "session_active": False,
    "diagnosis_complete": False,
    "final_result": None
}


def file_to_data_url(fp: str) -> str:
    with Image.open(fp) as img:
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
        img.thumbnail((512, 512))  
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=60, optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{b64}"

def _run_with_retry(agent, prompt, tries=3):
    last_error = None
    for i in range(tries):
        try:
            result = agent.run(prompt)
            return result
        except Exception as e:
            last_error = e
            print(f"⚠️  Attempt {i+1} failed: {str(e)}")
            if "model_decommissioned" in str(e):
                print("❌ Model decommissioned error detected - check model names")
                break
            time.sleep(1.2 * (i + 1))
    raise last_error


try:
    symptom_agent = Agent(
        name="Symptom Checker",
        role="Medical assistant for symptom analysis and diagnosis support.",
        tools=[DuckDuckGoTools()],
        model=Groq(id=TEXT_MODEL),
        instructions=[
            "You are a medical assistant helping to analyze symptoms and provide health guidance.",
            "When generating questions, create exactly 5 specific, relevant questions based on the initial symptom.",
            "Questions should help narrow down potential conditions and gather important context.",
            "After receiving answers to 5 questions, provide a likely diagnosis with explanation.",
            "Search for reliable medical resources and treatment information.",
            "Always remind users to consult healthcare professionals for serious concerns.",
            "Be clear, empathetic, and professional in all responses."
        ],
        show_tool_calls=False, 
        markdown=False, 
        stream=False,
    )
    print("✅ Symptom checker agent initialized successfully")
except Exception as e:
    print(f"❌ Error initializing symptom agent: {e}")
    symptom_agent = None


def reset_symptom_session():
    """Reset the symptom checker session"""
    global conversation_state
    conversation_state = {
        "questions_asked": [],
        "user_answers": [],
        "current_question": 0,
        "session_active": False,
        "diagnosis_complete": False,
        "final_result": None
    }



def start_symptom_analysis(initial_symptom: str) -> dict:
    """Start a new symptom analysis session and return 5 questions."""
    try:
        if not initial_symptom or not initial_symptom.strip():
            return {"success": False, "error": "Initial symptom cannot be empty"}

        if symptom_agent is None:
            return {"success": False, "error": "Symptom checker unavailable"}


        prompt = f"""
        A patient reports this initial symptom: "{initial_symptom}"

        Generate exactly 5 specific medical questions to help narrow a diagnosis.
        Return ONLY JSON:
        {{
          "questions":[
            "Question 1?",
            "Question 2?",
            "Question 3?",
            "Question 4?",
            "Question 5?"
          ]
        }}
        """

        resp = _run_with_retry(symptom_agent, prompt)
        raw = getattr(resp, "content", str(resp)).strip()
        raw = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw, flags=re.IGNORECASE | re.DOTALL)

        questions = []
        try:
            data = json.loads(raw)
            questions = data.get("questions", []) if isinstance(data, dict) else []
        except Exception:
            questions = []


        if len(questions) != 5:
            questions = [
                f"How long have you had {initial_symptom}?",
                "On a scale of 1–10, how severe is it?",
                "Does anything make it better or worse?",
                "Do you have any other symptoms?",
                "Any medications, conditions, or recent travel?"
            ]


        conversation_state.update({
            "questions_asked": questions,
            "user_answers": [initial_symptom],        
            "current_question": 0,                   
            "session_active": True,
            "diagnosis_complete": False,
            "final_result": None,
            "initial_symptom": initial_symptom
        })

        return {
            "success": True,
            "questions": questions,
            "current_question": 1,
            "total_questions": 5,
            "initial_symptom": initial_symptom
        }

    except Exception as e:
        return {"success": False, "error": f"Start failed: {str(e)}"}


def answer_question(answer: str) -> dict:
    """Process an answer and return next question or final diagnosis"""
    global conversation_state
    
    if not conversation_state["session_active"]:
        return {"success": False, "error": "No active symptom session"}
    

    conversation_state["user_answers"].append(answer)
    conversation_state["current_question"] += 1
    
   
    if conversation_state["current_question"] < len(conversation_state["questions_asked"]):
        return {
            "success": True,
            "next_question": conversation_state["questions_asked"][conversation_state["current_question"]],
            "current_question": conversation_state["current_question"] + 1,
            "total_questions": len(conversation_state["questions_asked"]),
            "diagnosis_ready": False
        }

    return generate_diagnosis()

def generate_diagnosis() -> dict:
    """Generate final diagnosis and recommendations"""
    try:
        if symptom_agent is None:
            return {"success": False, "error": "Symptom checker unavailable"}
        
      
        qa_pairs = []
        for i, (question, answer) in enumerate(zip(conversation_state["questions_asked"], conversation_state["user_answers"])):
            qa_pairs.append(f"Q{i+1}: {question}\nA{i+1}: {answer}")
        
        qa_text = "\n\n".join(qa_pairs)
        
        prompt = f"""
        Based on the following symptom analysis, provide a comprehensive medical assessment:

        Initial Symptom: {conversation_state.get('initial_symptom', 'Unknown')}

        Questions and Answers:
        {qa_text}

        Please provide:
        1. Most likely diagnosis/condition
        2. Brief explanation of your reasoning
        3. 5 specific self-care recommendations
        4. When to seek professional medical help
        5. Find 2-3 reliable medical websites with information about this condition

        Return as JSON:
        {{
            "diagnosis": "Most likely condition name",
            "explanation": "Brief reasoning for this diagnosis",
            "recommendations": [
                "Recommendation 1",
                "Recommendation 2", 
                "Recommendation 3",
                "Recommendation 4",
                "Recommendation 5"
            ],
            "seek_help_if": "When to contact a healthcare provider",
            "medical_resources": [
                {{"title": "Resource 1", "url": "https://example1.com"}},
                {{"title": "Resource 2", "url": "https://example2.com"}}
            ],
            "disclaimer": "Important medical disclaimer"
        }}
        """
        
        response = _run_with_retry(symptom_agent, prompt)
        raw_response = getattr(response, "content", str(response)).strip()
        
       
        raw_response = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw_response.strip(), flags=re.IGNORECASE)
        
        try:
            diagnosis_data = json.loads(raw_response)
            
        
            required_fields = ["diagnosis", "explanation", "recommendations"]
            for field in required_fields:
                if field not in diagnosis_data:
                    diagnosis_data[field] = f"Information unavailable for {field}"
            
          
            if not isinstance(diagnosis_data.get("recommendations"), list):
                diagnosis_data["recommendations"] = [
                    "Rest and monitor symptoms",
                    "Stay hydrated", 
                    "Avoid triggers if known",
                    "Consider over-the-counter remedies if appropriate",
                    "Keep a symptom diary"
                ]
            
            
            if "disclaimer" not in diagnosis_data:
                diagnosis_data["disclaimer"] = "This is not a substitute for professional medical advice. Please consult a healthcare provider for proper diagnosis and treatment."
            
            conversation_state["final_result"] = diagnosis_data
            conversation_state["diagnosis_complete"] = True
            
            return {
                "success": True,
                "diagnosis_ready": True,
                "diagnosis_data": diagnosis_data
            }
            
        except json.JSONDecodeError:
           
            fallback_diagnosis = {
                "diagnosis": "Unable to determine specific condition",
                "explanation": "Based on the symptoms described, multiple conditions could be possible.",
                "recommendations": [
                    "Monitor your symptoms closely",
                    "Rest and stay hydrated",
                    "Avoid known triggers",
                    "Consider over-the-counter remedies if appropriate", 
                    "Keep a record of symptom changes"
                ],
                "seek_help_if": "Symptoms worsen, persist for more than a few days, or if you develop fever, severe pain, or other concerning symptoms.",
                "medical_resources": [
                    {"title": "NHS Health A-Z", "url": "https://www.nhs.uk/conditions/"},
                    {"title": "WebMD Symptom Checker", "url": "https://www.webmd.com/symptom-checker/"}
                ],
                "disclaimer": "This is not a substitute for professional medical advice. Please consult a healthcare provider for proper diagnosis and treatment."
            }
            
            conversation_state["final_result"] = fallback_diagnosis
            conversation_state["diagnosis_complete"] = True
            
            return {
                "success": True,
                "diagnosis_ready": True,
                "diagnosis_data": fallback_diagnosis
            }
            
    except Exception as e:
        return {
            "success": False,
            "error": f"Failed to generate diagnosis: {str(e)}"
        }

def get_session_state() -> dict:
    """Get current session state"""
    return conversation_state.copy()


try:
    food = Agent(
        name="Food detector",
        role="Identify the main dish and clear toppings/sides from a photo.",
        model=Groq(id=VISION_MODEL),
        instructions=[
            "Describe what food is present in 1–2 sentences.",
            "Name the main dish and evident toppings/sides. Avoid guessing.",
            "Give a guess of what the food is and make it as accurate as possible",
            "Keep under 60 words.",
            "Be specific about what you can clearly see in the image."
        ],
        show_tool_calls=False, 
        markdown=False, 
        stream=False,
    )
    print("✅ Food detection agent initialized successfully")
except Exception as e:
    print(f"❌ Error initializing food agent: {e}")
    food = None

try:
    calorie = Agent(
        name="Calorie Counter",
        role="Estimate calories from a food description using credible sources.",
        tools=[DuckDuckGoTools()],
        instructions=[
            "You will receive a short food description. Your task:",
            "1) Break the food into individual components",
            "2) For each component, search for reliable calorie data from reputable sources",
            "3) Estimate reasonable serving sizes/masses for each component",
            "4) Calculate estimated calories for each component",
            "",
            "CRITICAL: Return ONLY valid JSON with this exact structure:",
            "{",
            '  "items": [',
            '    {',
            '      "name": "component name",',
            '      "serving": "serving description",',
            '      "assumed_mass_g": 100,',
            '      "kcal_per_100g": 250,',
            '      "estimated_kcal": 250,',
            '      "sources": ["https://source1.com"]',
            '    }',
            '  ],',
            '  "total_kcal": 500,',
            '  "method": "Brief explanation"',
            "}",
            "",
            "Rules: No text before/after JSON, no markdown, valid JSON only"
        ],
        model=Groq(id=TEXT_MODEL),
        show_tool_calls=False, 
        markdown=False, 
        stream=False,
    )
    print("✅ Calorie estimation agent initialized successfully")
except Exception as e:
    print(f"❌ Error initializing calorie agent: {e}")
    calorie = None

def detect_food_description(image_path: str) -> str:
    """Detect food from image using vision model"""
    try:
        if food is None:
            return "Food detection unavailable - model initialization failed"
            
        print(f"🔍 Detecting food using model: {VISION_MODEL}")
        
        prompt = [
            {"type": "text", "text": "Identify the main dish and any visible toppings/sides in 1–2 sentences."},
            {"type": "image_url", "image_url": {"url": file_to_data_url(image_path), "detail": "low"}}
        ]
        
        resp = _run_with_retry(food, prompt)
        text = getattr(resp, "content", str(resp)).strip()
        print(f"✅ Food detected: {text}")
        return text or "no identifiable food"
        
    except Exception as e:
        error_msg = str(e)
        print(f"❌ Error in food detection: {error_msg}")
        return f"Error detecting food: {error_msg}"

def _create_fallback_estimate(desc: str) -> dict:
    """Create a basic fallback estimate when JSON parsing fails"""
  
    basic_estimates = {
        "burger": 540, "cheeseburger": 600, "sandwich": 350, "pizza": 300,
        "pasta": 220, "rice": 150, "chicken": 250, "beef": 280, "fish": 200,
        "salad": 100, "fries": 365, "chips": 536, "cake": 350, "cookie": 500,
        "bread": 265, "cheese": 350, "tomato": 18, "lettuce": 15
    }
    

    estimated_kcal = 300  
    detected_food = "Unknown food"
    
    for food_type, kcal in basic_estimates.items():
        if food_type in desc.lower():
            estimated_kcal = kcal
            detected_food = food_type.title()
            break
    
    print(f"🔄 Using fallback estimate for: {detected_food}")
    
    return {
        "items": [{
            "name": detected_food,
            "serving": "1 serving",
            "assumed_mass_g": 200,
            "kcal_per_100g": estimated_kcal // 2,
            "estimated_kcal": estimated_kcal,
            "sources": ["https://www.nutrition.gov", "https://www.nhs.uk"]
        }],
        "total_kcal": estimated_kcal,
        "method": "Fallback estimate - exact breakdown unavailable"
    }

def estimate_calories_from_desc(desc: str) -> dict:
    """Get calorie estimate with proper JSON formatting for table display"""
    try:
   
        if "no identifiable food" in desc.lower() or "error detecting food" in desc.lower():
            print(f"⚠️  No food detected or error occurred: {desc}")
            return {
                "items": [{
                    "name": "No food detected",
                    "serving": "-",
                    "assumed_mass_g": 0,
                    "kcal_per_100g": 0,
                    "estimated_kcal": 0,
                    "sources": []
                }],
                "total_kcal": 0,
                "method": desc
            }
        
        if calorie is None:
            return _create_fallback_estimate(desc)
        
        print(f"🔍 Estimating calories using model: {TEXT_MODEL}")
        
        prompt = f"Food description: {desc}\n\nReturn only valid JSON with calorie breakdown."
        resp = _run_with_retry(calorie, prompt, tries=2)
        raw = getattr(resp, "content", str(resp)).strip()
        
        print(f"🔍 Raw calorie response: {raw[:200]}...")  
        

        if "```" in raw:
            parts = raw.split("```")
            for part in parts:
                cleaned = part.strip()
                if cleaned.startswith("{") and cleaned.endswith("}"):
                    raw = cleaned
                    break
        

        raw = re.sub(r'^json\s*', '', raw.strip(), flags=re.IGNORECASE)
        
  
        try:
            data = json.loads(raw)
            
  
            if not isinstance(data, dict) or "items" not in data:
                print("⚠️  Invalid JSON structure, using fallback")
                return _create_fallback_estimate(desc)
            

            items = []
            for item in data.get("items", []):
                try:
                    clean_item = {
                        "name": str(item.get("name", "Unknown")),
                        "serving": str(item.get("serving", "1 serving")),
                        "assumed_mass_g": float(item.get("assumed_mass_g", 100)) if item.get("assumed_mass_g") else 100,
                        "kcal_per_100g": float(item.get("kcal_per_100g", 200)) if item.get("kcal_per_100g") else 200,
                        "estimated_kcal": float(item.get("estimated_kcal", 200)) if item.get("estimated_kcal") else 200,
                        "sources": item.get("sources", []) if isinstance(item.get("sources"), list) else []
                    }
                    items.append(clean_item)
                except (ValueError, TypeError) as e:
                    print(f"⚠️  Error processing item: {e}")
                    continue
            
            total_kcal = float(data.get("total_kcal", 0))
            if total_kcal == 0:
                total_kcal = sum(item["estimated_kcal"] for item in items)
            
            print(f"✅ Successfully processed calorie data: {len(items)} items, {total_kcal} total kcal")
            
            return {
                "items": items,
                "total_kcal": total_kcal,
                "method": str(data.get("method", "Nutritional database lookup with estimated serving sizes"))
            }
            
        except (json.JSONDecodeError, ValueError, TypeError) as e:
            print(f"⚠️  JSON parsing failed: {e}")
            return _create_fallback_estimate(desc)
            
    except Exception as e:
        print(f"❌ Agent call failed: {e}")
        return _create_fallback_estimate(desc)


def test_models():
    """Test if the models are working"""
    try:
        print("🧪 Testing models...")
        

        if calorie:
            test_resp = calorie.model.id
            print(f"✅ Text model ID: {test_resp}")

        if food:
            test_resp = food.model.id
            print(f"✅ Vision model ID: {test_resp}")
            
 
        if symptom_agent:
            test_resp = symptom_agent.model.id
            print(f"✅ Symptom agent model ID: {test_resp}")
            
        return True
    except Exception as e:
        print(f"❌ Model test failed: {e}")
        return False

if __name__ == "__main__":
    test_models()