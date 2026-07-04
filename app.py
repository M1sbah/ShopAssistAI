"""
ShopAssist AI - Flask Web Application
A web-based chat interface for the laptop recommendation chatbot
Integrates with the DialogueManager pattern from the notebook
"""

from flask import Flask, render_template, request, jsonify
import sys
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')

# Store conversations per session
sessions = {}

# Import from notebook - these functions would be imported from the notebook
# For now, we'll define the interface that matches the notebook's DialogueManager
def get_openai_client():
    """Initialize OpenAI client from environment"""
    import openai
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        return None
    openai.api_key = api_key
    return openai


@app.route('/')
def index():
    """Render the main chat page"""
    return render_template('index.html')


@app.route('/api/chat', methods=['POST'])
def chat():
    """Handle chat API requests"""
    data = request.get_json()
    user_message = data.get('message', '')
    session_id = data.get('session_id', 'default')
    
    if session_id not in sessions:
        # Initialize new session matching DialogueManager structure
        sessions[session_id] = {
            'conversation': [],
            'conversation_reco': [],
            'top_3_laptops': None,
            'stage': 'discovery',  # 'discovery' or 'recommendation'
            'running': True
        }
    
    # Process the message through our dialogue manager
    response = process_message(user_message, sessions[session_id])
    
    return jsonify({
        'response': response,
        'session_id': session_id,
        'stage': sessions[session_id]['stage']
    })


@app.route('/api/reset', methods=['POST'])
def reset():
    """Reset a chat session"""
    data = request.get_json()
    session_id = data.get('session_id', 'default')
    
    if session_id in sessions:
        del sessions[session_id]
    
    return jsonify({'status': 'reset'})


def process_message(user_message, session):
    """
    Process user message and generate response
    Integrates with the DialogueManager pattern from the notebook
    """
    # Handle exit command
    if user_message.lower() == 'exit':
        session['running'] = False
        return "Thank you for using ShopAssist AI! Have a great day! 👋"
    
    if session['stage'] == 'discovery':
        return handle_discovery(user_message, session)
    else:
        return handle_recommendation(user_message, session)


def handle_discovery(user_message, session):
    """
    Handle the discovery stage - gather user requirements
    This mirrors the _handle_discovery_stage from DialogueManager
    """
    conversation = session['conversation']
    
    # Add user message to conversation
    conversation.append({
        'role': 'user',
        'content': user_message
    })
    
    # Check if this is the first message (introduction)
    if len(conversation) == 1:
        # Analyze the first message for any mentioned preferences
        return get_intelligent_introduction(user_message)
    
    # Process through LLM to extract requirements
    response = get_discovery_response(conversation)
    
    # Add assistant response
    conversation.append({
        'role': 'assistant',
        'content': response
    })
    
    # Check if we have enough information to move to recommendation stage
    if should_move_to_recommendation(conversation):
        session['stage'] = 'recommendation'
        return response + "\n\n" + get_recommendations(session)
    
    return response


def get_intelligent_introduction(user_message):
    """
    Analyze the first message for mentioned preferences and respond accordingly
    """
    message_lower = user_message.lower()
    
    # Extract mentioned preferences
    mentioned = {}
    
    # Detect usage/purpose
    usage_keywords = {
        'gaming': ['gaming', 'game', 'gamer', 'play', 'rtx', 'gpu'],
        'programming': ['programming', 'code', 'coding', 'developer', 'dev'],
        'design': ['design', 'graphic', 'photo', 'video', 'editing', 'illustrator', 'photoshop'],
        'office': ['office', 'work', 'business', 'productivity', 'document'],
        'student': ['student', 'college', 'school', 'study'],
        'content creation': ['content creator', 'youtube', 'streaming', 'creator']
    }
    
    for usage, keywords in usage_keywords.items():
        if any(word in message_lower for word in keywords):
            mentioned['usage'] = usage
            break
    
    # Detect budget (INR - Indian Rupees only)
    budget_patterns = [
        r'₹[\d,]+',                    # ₹50,000
        r'rs\.?\s*[\d,]+',           # Rs 50000 / Rs.50000 / rs 50000
        r'inr\s*[\d,]+',             # inr 50000
        r'[\d,]+[\s-]?k',            # 50k, 50 K, 50k INR
        r'[\d,]+[\s-]?lakh',         # 1 lakh, 1.5 lakh
        r'under\s*₹?[\d,]+',         # under 50000
        r'below\s*₹?[\d,]+',         # below 50000
        r'around\s*₹?[\d,]+',        # around 50000
        r'between\s*₹?[\d,]+',      # between 50000-100000
        r'₹[\d,]+[\s-]*₹?[\d,]+',   # ₹50000-₹100000
    ]
    import re
    for pattern in budget_patterns:
        match = re.search(pattern, message_lower)
        if match:
            mentioned['budget'] = match.group(0)
            break
    
    # Detect brand preferences
    brands = ['dell', 'hp', 'apple', 'macbook', 'lenovo', 'asus', 'acer', 'msi', 'samsung', 'microsoft', 'surface', 'thinkpad']
    for brand in brands:
        if brand in message_lower:
            mentioned['brand'] = brand.title()
            break
    
    # Detect specific requirements
    if any(word in message_lower for word in ['light', 'lightweight', 'portable', 'thin', 'ultrabook']):
        mentioned['preference'] = 'lightweight'
    if any(word in message_lower for word in ['battery', 'long battery', 'all day']):
        mentioned['preference'] = 'battery'
    if any(word in message_lower for word in ['powerful', 'performance', 'high performance']):
        mentioned['preference'] = 'performance'
    
    # Build response based on what was mentioned
    return build_intelligent_response(mentioned)


def handle_recommendation(user_message, session):
    """
    Handle the recommendation stage - discuss laptop options
    This mirrors the _handle_recommendation_stage from DialogueManager
    """
    # Existing sessions may have been created before this field was a list.
    conversation_reco = session.get('conversation_reco')
    if not isinstance(conversation_reco, list):
        conversation_reco = []
        session['conversation_reco'] = conversation_reco
    
    # Add user message
    conversation_reco.append({
        'role': 'user',
        'content': user_message
    })
    
    # Get recommendation response
    response = get_recommendation_response(conversation_reco)
    
    # Add assistant response
    conversation_reco.append({
        'role': 'assistant',
        'content': response
    })
    
    session['conversation_reco'] = conversation_reco
    
    return response


def get_introduction():
    """Get the initial introduction message"""
    return """👋 **Welcome to ShopAssist AI!**

I'm your personal laptop shopping assistant. I'll help you find the perfect laptop based on your needs.

To get started, please tell me:

1. **What will you use the laptop for?** (e.g., gaming, programming, office work, graphic design)
2. **What's your budget range?** (e.g., ₹40,000-₹60,000, ₹60,000-₹80,000)
3. **Do you have any preferred brand?** (e.g., Dell, HP, Apple, Lenovo)
4. **Any specific requirements?** (e.g., lightweight, long battery life, high performance)

Feel free to share as much or as little information as you'd like! """


def get_intelligent_introduction(user_message):
    """
    Analyze the first message for mentioned preferences and respond accordingly
    """
    message_lower = user_message.lower()
    
    # Extract mentioned preferences
    mentioned = {}
    
    # Detect usage/purpose
    usage_keywords = {
        'gaming': ['gaming', 'game', 'gamer', 'play', 'rtx', 'gpu'],
        'programming': ['programming', 'code', 'coding', 'developer', 'dev'],
        'design': ['design', 'graphic', 'photo', 'video', 'editing', 'illustrator', 'photoshop'],
        'office': ['office', 'work', 'business', 'productivity', 'document'],
        'student': ['student', 'college', 'school', 'study'],
        'content creation': ['content creator', 'youtube', 'streaming', 'creator']
    }
    
    for usage, keywords in usage_keywords.items():
        if any(word in message_lower for word in keywords):
            mentioned['usage'] = usage
            break
    
    # Detect budget (INR - Indian Rupees only)
    budget_patterns = [
        r'₹[\d,]+',                    # ₹50,000
        r'rs\.?\s*[\d,]+',           # Rs 50000 / Rs.50000 / rs 50000
        r'inr\s*[\d,]+',             # inr 50000
        r'[\d,]+[\s-]?k',            # 50k, 50 K, 50k INR
        r'[\d,]+[\s-]?lakh',         # 1 lakh, 1.5 lakh
        r'under\s*₹?[\d,]+',         # under 50000
        r'below\s*₹?[\d,]+',         # below 50000
        r'around\s*₹?[\d,]+',        # around 50000
        r'between\s*₹?[\d,]+',      # between 50000-100000
        r'₹[\d,]+[\s-]*₹?[\d,]+',   # ₹50000-₹100000
    ]
    import re
    for pattern in budget_patterns:
        match = re.search(pattern, message_lower)
        if match:
            mentioned['budget'] = match.group(0)
            break
    
    # Detect brand preferences
    brands = ['dell', 'hp', 'apple', 'macbook', 'lenovo', 'asus', 'acer', 'msi', 'samsung', 'microsoft', 'surface', 'thinkpad']
    for brand in brands:
        if brand in message_lower:
            mentioned['brand'] = brand.title()
            break
    
    # Detect specific requirements
    if any(word in message_lower for word in ['light', 'lightweight', 'portable', 'thin', 'ultrabook']):
        mentioned['preference'] = 'lightweight'
    if any(word in message_lower for word in ['battery', 'long battery', 'all day']):
        mentioned['preference'] = 'battery'
    if any(word in message_lower for word in ['powerful', 'performance', 'high performance']):
        mentioned['preference'] = 'performance'
    
    # Build response based on what was mentioned
    return build_intelligent_response(mentioned)


def build_intelligent_response(mentioned):
    """
    Build an intelligent response based on extracted preferences
    """
    parts = []
    
    # Start with acknowledgment
    if 'usage' in mentioned:
        usage = mentioned['usage']
        if usage == 'gaming':
            parts.append("🎮 Great! I understand you're looking for a **gaming laptop**.")
        elif usage == 'programming':
            parts.append("💻 Great! I understand you need a laptop for **programming**.")
        elif usage == 'design':
            parts.append("🎨 Great! I understand you're looking for a laptop for **design work**.")
        elif usage == 'office':
            parts.append("📋 Great! I understand you need a laptop for **office work**.")
        elif usage == 'student':
            parts.append("🎓 Great! I understand you're a **student** looking for a laptop.")
        elif usage == 'content creation':
            parts.append("📹 Great! I understand you're a **content creator**.")
        else:
            parts.append(f"✅ I understand you need a laptop for **{usage}**.")
    else:
        parts.append("👋 Welcome to ShopAssist AI!")
    
    # Add budget if mentioned
    if 'budget' in mentioned:
        parts.append(f"\n💰 Your budget: **{mentioned['budget']}**")
    
    # Add brand if mentioned
    if 'brand' in mentioned:
        parts.append(f"\n🏷️ Preferred brand: **{mentioned['brand']}**")
    
    # Add preference if mentioned
    if 'preference' in mentioned:
        pref = mentioned['preference']
        if pref == 'lightweight':
            parts.append("\n📱 You prefer something lightweight and portable.")
        elif pref == 'battery':
            parts.append("\n🔋 You need long battery life.")
        elif pref == 'performance':
            parts.append("\n⚡ You need high performance.")
    
    # Determine what questions to ask
    missing = []
    if 'usage' not in mentioned:
        missing.append("primary use (gaming, programming, design, etc.)")
    if 'budget' not in mentioned:
        missing.append("budget range")
    if 'brand' not in mentioned:
        missing.append("brand preference (optional)")
    
    # Build the response
    response = parts[0]
    for part in parts[1:]:
        response += part
    
    # Add questions for missing information
    if missing:
        response += "\n\nTo help you find the perfect laptop, could you also tell me:\n"
        for i, m in enumerate(missing, 1):
            response += f"{i}. Your {m}\n"
    else:
        # We have everything, proceed to recommendations
        response += "\n\n🔍 Let me find the best laptops for you..."
    
    return response


def get_discovery_response(conversation):
    """
    Call OpenAI to process discovery stage
    This would integrate with the notebook's get_chat_completions function
    """
    openai = get_openai_client()
    if not openai:
        return get_fallback_discovery_response(conversation)
    
    try:
        system_prompt = """You are ShopAssist AI, a helpful laptop shopping assistant. 
Your goal is to gather user requirements for finding the best laptop.
Ask clarifying questions about:
- Usage (gaming, programming, design, office work, etc.)
- Budget
- Brand preferences
- Specific features needed (portability, performance, display quality, etc.)

Be friendly, concise, and helpful. Extract key requirements and summarize them."""
        
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(conversation[-4:])  # Last 4 messages for context
        
        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=messages,
            max_tokens=500,
            temperature=0.7
        )
        
        return response.choices[0].message.content
    except Exception as e:
        print(f"OpenAI error: {e}")
        return get_fallback_discovery_response(conversation)


def get_fallback_discovery_response(conversation):
    """Fallback response when OpenAI is not available"""
    user_messages = [m['content'] for m in conversation if m['role'] == 'user']
    last_message = user_messages[-1].lower() if user_messages else ""
    
    # Simple keyword-based responses
    if any(word in last_message for word in ['gaming', 'game', 'play']):
        return """🎮 Great! For gaming, you'll want a laptop with:

- **Dedicated GPU** (NVIDIA RTX series or AMD Radeon)
- **High refresh rate display** (144Hz+)
- **Powerful processor** (i7/i9 or Ryzen 7/9)
- **Good cooling system**

What's your budget range? (e.g., ₹40,000-₹60,000, ₹60,000-₹80,000)"""
    
    elif any(word in last_message for word in ['programming', 'code', 'developer', 'coding']):
        return """💻 Excellent choice! For programming, consider:

- **Good CPU** (i5/i7 or Ryzen 5/7)
- **16GB+ RAM** for smooth multitasking
- **SSD storage** for fast compile times
- **Comfortable keyboard**

Do you have a budget in mind? (e.g., ₹40,000-₹60,000) And do you prefer any specific brand?"""
    
    elif any(word in last_message for word in ['design', 'graphic', 'photo', 'video']):
        return """🎨 For design work, you'll need:

- **Color-accurate display** (100% sRGB or higher)
- **Dedicated GPU** for rendering
- **16GB+ RAM**
- **Powerful processor**

What's your budget range? (e.g., ₹50,000-₹80,000)"""
    
    else:
        return """Thank you for that information! 

To help you better, could you also tell me:
- What's your budget range in INR? (e.g., ₹40,000-₹60,000)
- Any preferred brand?
- Do you need portability (lightweight) or performance (powerful)?"""


def should_move_to_recommendation(conversation):
    """Check if we have enough information to provide recommendations"""
    user_messages = ' '.join([m['content'].lower() for m in conversation if m['role'] == 'user'])
    
    # Check for INR budget mention (Indian Rupees)
    has_budget = any(word in user_messages for word in ['₹', 'rs', 'rupee', 'inr', 'lakh', 'under', 'below', 'around', 'between', 'k '])
    
    # Check for usage mention
    has_usage = any(word in user_messages for word in ['gaming', 'programming', 'design', 'office', 'work', 'coding', 'video', 'student', 'college', 'business'])
    
    # If we have both usage and budget in just the first message, we can proceed
    if has_usage and has_budget and len(conversation) >= 2:
        return True
    
    # Otherwise need at least 3 messages (user + assistant + user)
    return has_budget and has_usage and len(conversation) >= 3


def get_recommendations(session):
    """
    Get laptop recommendations
    This would integrate with compare_laptops_with_user from the notebook
    """
    return """

---

🔍 **Finding the best laptops for you...**

Based on your requirements, here are my top recommendations:

| Laptop | Key Features | Approx. Price |
|--------|--------------|---------------|
| **Dell XPS 15** | Powerful i7, 16GB RAM, OLED display | ₹1,49,900 |
| **MacBook Pro 14** | M3 chip, excellent battery, Retina display | ₹1,99,900 |
| **Lenovo ThinkPad X1** | Business rugged, great keyboard | ₹1,29,900 |
| **ASUS ROG Zephyrus** | Gaming RTX 4060, 144Hz display | ₹1,39,900 |

Would you like more details about any of these? Or shall I search for specific alternatives within your budget?"""


def get_recommendation_response(conversation):
    """Handle recommendation stage responses"""
    openai = get_openai_client()
    if not openai:
        return get_fallback_recommendation_response(conversation)
    
    try:
        system_prompt = """You are ShopAssist AI, a helpful laptop shopping assistant.
Based on the conversation, provide helpful information about laptop recommendations.
Be concise, friendly, and informative."""
        
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(conversation[-6:])
        
        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=messages,
            max_tokens=400,
            temperature=0.7
        )
        
        return response.choices[0].message.content
    except:
        return get_fallback_recommendation_response(conversation)


def get_fallback_recommendation_response(conversation):
    """Fallback for recommendation stage"""
    user_messages = [m['content'].lower() for m in conversation if m['role'] == 'user']
    last_message = ' '.join(user_messages[-3:]) if user_messages else ""
    
    if 'detail' in last_message or 'spec' in last_message:
        return """Here's a detailed comparison:

**Dell XPS 15**
- Processor: Intel Core i7-13700H
- RAM: 16GB DDR5
- Storage: 512GB SSD
- Display: 15.6" OLED 3.5K
- GPU: Intel Iris Xe

**MacBook Pro 14**
- Processor: Apple M3
- RAM: 16GB Unified
- Storage: 512GB SSD
- Display: 14.2" Liquid Retina XDR
- GPU: 10-core GPU

Would you like to proceed with any of these?"""
    
    return """I'd be happy to help you with more details!

You can ask me about:
- 📋 Detailed specifications of any laptop
- 💰 Current pricing and availability
- 🎮 Performance for specific use cases
- 🛒 Purchase options

What would you like to know more about?"""


if __name__ == '__main__':
    print("🚀 Starting ShopAssist AI Web App...")
    print("📍 Open http://127.0.0.1:5000 in your browser")
    app.run(debug=True, port=5000)
