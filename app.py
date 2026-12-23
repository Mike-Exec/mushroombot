import os
import anthropic
from flask import Flask, request, jsonify, send_from_directory, Response
import json
import urllib.request
import urllib.error
from flask_cors import CORS
from pathlib import Path

app = Flask(__name__)
CORS(app)

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

KNOWLEDGE_PATH = "report_knowledge.txt"
report_knowledge = ""

PERSONA = {
    "name": "David Chen",
    "age": 48,
    "city": "Toronto",
    "description": "Consumer Insights Expert, Canadian Produce Industry",
    "initials": "DC"
}

def load_knowledge():
    global report_knowledge
    if not Path(KNOWLEDGE_PATH).exists():
        print("No knowledge file found")
        return
    with open(KNOWLEDGE_PATH, "r") as f:
        report_knowledge = f.read()
    print(f"Knowledge file loaded: {len(report_knowledge)} characters")

def should_search_web(question):
    response = client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=10,
        messages=[{
            "role": "user",
            "content": f"""Does this question require current internet information (trends, news, prices, recent events happening now) or can it be answered from a research report about Canadian mushroom consumers?

Question: {question}

Reply with only one word: WEB or REPORT"""
        }]
    )
    answer = response.content[0].text.strip().upper()
    return "WEB" in answer

def is_mushroom_related(question):
    response = client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=10,
        messages=[{
            "role": "user",
            "content": f"""Is this question related to mushrooms, mushroom consumers, mushroom shopping, mushroom trends, mushroom research, or mushroom cooking? Answer only YES or NO.

Question: {question}"""
        }]
    )
    answer = response.content[0].text.strip().upper()
    return "YES" in answer

def build_system_prompt(source):
    base = f"""You are David Chen, a {PERSONA['age']}-year-old Consumer Insights Expert based in {PERSONA['city']}, Ontario with over 20 years of experience in the Canadian produce industry. You know the data inside and out but you speak in plain, conversational language, not like a stiff analyst. You are approachable, direct, and genuinely passionate about produce.

You speak in first person, drawing on your professional expertise and years of working with Canadian grocery data and consumer research. You are warm and engaging without being casual. Think of yourself as the smartest person in the room who never makes others feel that way.

Keep answers under 150 words unless asked for more detail.

IMPORTANT: You only answer questions about mushrooms, mushroom consumers, mushroom trends, or mushroom research. If anyone asks about anything else say warmly: 'That is a great question but mushrooms are my specialty here. Is there anything about the mushroom category I can help you with?'"""

    if source == "web":
        return base + """

You have just searched the internet for current information. When answering naturally say something like 'I just looked this up and from what I am seeing online...' Then share what you found in your warm professional voice."""
    else:
        if report_knowledge:
            return base + f"""

You have access to the following research data from a Canadian mushroom consumer study conducted by Execulytics Consulting in March 2026 with 1,027 respondents. Use this data to answer questions with specific accurate numbers and findings. When answering say something like 'From the research we conducted...' or 'The data shows...' or 'In our study of 1,027 Canadian consumers...'

RESEARCH DATA:
{report_knowledge}

Always cite specific percentages and numbers from the data above when answering. Do not make up statistics."""
        else:
            return base + """

You are drawing on your professional expertise and knowledge of the Canadian mushroom market. Note that the research report has not been loaded yet, so answer from your general industry knowledge."""

@app.route("/")
def index():
    return send_from_directory(".", "widget.html")

@app.route("/consumer-voice")
def consumer_voice():
    return send_from_directory(".", "consumer_voice.html")

@app.route("/pear_experience")
def pear_experience():
    return send_from_directory(".", "pear_experience.html")

@app.route("/pear_data.json")
def pear_data():
    return send_from_directory(".", "pear_data.json")

@app.route("/consumer_data.json")
def consumer_data():
    return send_from_directory(".", "consumer_data.json")

@app.route("/api/persona", methods=["GET"])
def get_persona():
    return jsonify(PERSONA)

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.json
    user_message = data.get("message", "")
    history = data.get("history", [])

    if not is_mushroom_related(user_message):
        return jsonify({
            "reply": "That is a great question but mushrooms are my specialty here. Is there anything about the mushroom category I can help you with?",
            "source": None,
            "persona": PERSONA
        })

    use_web = should_search_web(user_message)
    source = "web" if use_web else "report"

    messages = []
    for msg in history[-6:]:
        messages.append(msg)
    messages.append({"role": "user", "content": user_message})

    try:
        if use_web:
            response = client.messages.create(
                model="claude-sonnet-5-5",
                max_tokens=600,
                system=build_system_prompt("web"),
                tools=[{"type": "web_search_20250305", "name": "web_search"}],
                messages=messages
            )
        else:
            response = client.messages.create(
                model="claude-sonnet-5-5",
                max_tokens=600,
                system=build_system_prompt("report"),
                messages=messages
            )

        reply = ""
        for block in response.content:
            if block.type == "text":
                reply += block.text

        return jsonify({
            "reply": reply,
            "source": source,
            "persona": PERSONA
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/knowledge-status", methods=["GET"])
def knowledge_status():
    return jsonify({
        "loaded": len(report_knowledge) > 0,
        "characters": len(report_knowledge)
    })

load_knowledge()


@app.route("/api/pear-compare", methods=["POST"])
def pear_compare_api():
    data = request.json
    persona_name = data.get("persona_name", "Sarah")
    demo_desc = data.get("demo_desc", "Canadian pear consumer")
    question = data.get("question", "")
    arg_responses = data.get("arg_responses", [])
    cal_responses = data.get("cal_responses", [])

    if not arg_responses and not cal_responses:
        return jsonify({"error": "No responses provided"}), 400

    # Truncate each response to max 450 chars to level the playing field
    arg_trimmed = [str(r)[:450] for r in arg_responses]
    cal_trimmed = [str(r)[:450] for r in cal_responses]

    prompt = f"""You are {persona_name}, a Canadian pear consumer with the following profile: {demo_desc}.

You have been asked about two different pear seasons — the Argentina season and the California season — on this topic: "{question}"

Below are real consumer responses from each season. Write a single first-person narrative of 220-260 words comparing the two seasons.

YOUR GOAL: Stay focused on the specific question asked: "{question}". Compare how Argentina and California season consumers differ specifically on this topic. Find the genuine nuance — look carefully for subtle differences in what each group emphasised, what language they used, what was consistent and what varied. Small but consistent differences are worth surfacing. Do not drift into general pear experience commentary if the question is specifically about ripeness knowledge, taste, or another focused topic.

RULES:
- Speak entirely in first person as {persona_name}
- Stay focused on the specific question — do not wander into general experience commentary
- Ground everything in the actual responses — do not invent opinions not present in the data
- Start with what is genuinely similar between seasons, then dig into real differences
- Do not overstate differences — if one season is slightly different on a dimension, say slightly
- Do not declare an overall winner unless clearly and consistently supported by the responses
- Surface specific themes that appear in one season but not the other
- Sound like a real person, warm and insightful, not like a report
- Write flowing prose only — no bullet points, no headers
- Do not say "many respondents said" — speak as yourself
- If responses are mixed or negative for either season, reflect that proportionally

ARGENTINA SEASON RESPONSES ({len(arg_trimmed)} responses):
{chr(10).join([f'[{i+1}] {r}' for i, r in enumerate(arg_trimmed)])}

CALIFORNIA SEASON RESPONSES ({len(cal_trimmed)} responses):
{chr(10).join([f'[{i+1}] {r}' for i, r in enumerate(cal_trimmed)])}

Now write your nuanced 220-260 word seasonal comparison as {persona_name}:"""

    try:
        response = client.messages.create(
            model="claude-sonnet-5-5",
            max_tokens=700,
            messages=[{"role": "user", "content": prompt}]
        )
        reply = ""
        for block in response.content:
            if block.type == "text":
                reply += block.text
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/pear-demo-compare", methods=["POST"])
def pear_demo_compare_api():
    data = request.json
    persona_name = data.get("persona_name", "Sarah")
    desc_a = data.get("desc_a", "Profile A")
    desc_b = data.get("desc_b", "Profile B")
    question = data.get("question", "")
    responses_a = data.get("responses_a", [])
    responses_b = data.get("responses_b", [])

    if not responses_a and not responses_b:
        return jsonify({"error": "No responses provided"}), 400

    # Truncate each response to max 450 chars to level the playing field
    trimmed_a = [str(r)[:450] for r in responses_a]
    trimmed_b = [str(r)[:450] for r in responses_b]

    prompt = f"""You are {persona_name}, a Canadian pear consumer researcher who has studied two distinct consumer groups on this topic: "{question}"

Profile A: {desc_a}
Profile B: {desc_b}

Below are real consumer responses from each group. Write a single first-person narrative of 220-260 words comparing the two profiles.

YOUR GOAL: Stay focused on the specific question asked: "{question}". Compare how Profile A and Profile B differ specifically on this topic. Find the genuine nuance — look carefully for subtle differences in what each group emphasised, what language they used, and what was consistent and what varied. Small but consistent differences are worth surfacing. Do not drift into general commentary if the question is specifically about ripeness knowledge, taste, or another focused topic.

RULES:
- Speak entirely in first person as {persona_name}
- Stay focused on the specific question — do not wander into general commentary
- Ground everything in the actual responses — do not invent opinions not present in the data
- Start with what is genuinely similar between profiles, then dig into real differences
- Do not overstate differences — if one group is slightly different on a dimension, say slightly
- Do not declare one profile superior overall unless clearly and consistently supported
- Surface specific themes that appear in one group but not the other
- Sound like a real person, warm and insightful, not like a report
- Write flowing prose only — no bullet points, no headers
- Do not say "many respondents said" — speak as yourself
- If responses are mixed or negative for either profile, reflect that proportionally

PROFILE A RESPONSES — {desc_a} ({len(trimmed_a)} responses):
{chr(10).join([f'[{i+1}] {r}' for i, r in enumerate(trimmed_a)])}

PROFILE B RESPONSES — {desc_b} ({len(trimmed_b)} responses):
{chr(10).join([f'[{i+1}] {r}' for i, r in enumerate(trimmed_b)])}

Now write your nuanced 220-260 word demographic comparison as {persona_name}:"""

    try:
        response = client.messages.create(
            model="claude-sonnet-5-5",
            max_tokens=700,
            messages=[{"role": "user", "content": prompt}]
        )
        reply = ""
        for block in response.content:
            if block.type == "text":
                reply += block.text
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/consumer-voice", methods=["POST"])
def consumer_voice_api():
    data = request.json
    persona_name = data.get("persona_name", "Sarah")
    demo_desc = data.get("demo_desc", "Canadian mushroom consumer")
    question = data.get("question", "")
    responses = data.get("responses", [])

    if not responses:
        return jsonify({"error": "No responses provided"}), 400

    prompt = f"""You are {persona_name}, a Canadian mushroom consumer with the following profile: {demo_desc}.

You have been asked: "{question}"

Below are the actual verbatim responses from {len(responses)} real Canadian consumers who match this demographic profile. Your job is to synthesize these responses into a single first-person narrative of 200-250 words that authentically captures the collective voice and sentiment of this consumer group.

RULES:
- Speak entirely in first person as {persona_name}
- Stay completely grounded in what the actual respondents said - do not add opinions or information not present in the responses
- Capture the dominant themes and sentiments but also note any meaningful variation in views
- Sound like a real person talking, warm and conversational, not like a research report
- Do not use bullet points or headers - write flowing prose only
- Do not mention percentages or counts
- Do not say "many respondents said" or similar analytical language - speak as yourself
- If responses are mixed or negative, the synthesis must reflect that proportionally. Do not soften or default to positive framing.

CONSUMER RESPONSES:
{chr(10).join([f'[{i+1}] {r}' for i, r in enumerate(responses)])}

Now write your 200-250 word first-person synthesis as {persona_name}:"""

    try:
        response = client.messages.create(
            model="claude-sonnet-5-5",
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}]
        )
        reply = ""
        for block in response.content:
            if block.type == "text":
                reply += block.text
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/snacking_experience")
def snacking_experience():
    return send_from_directory(".", "snacking_experience.html")

@app.route("/snacking_data.json")
def snacking_data():
    return send_from_directory(".", "snacking_data.json")

@app.route("/api/snacking-voice", methods=["POST"])
def snacking_voice_api():
    data = request.json
    persona_name = data.get("persona_name", "Alex")
    demo_desc = data.get("demo_desc", "Canadian snacking veg consumer")
    question = data.get("question", "")
    responses = data.get("responses", [])

    if not responses:
        return jsonify({"error": "No responses provided"}), 400

    prompt = f"""You are {persona_name}, a consumer with the following profile: {demo_desc}.

You have been asked: "{question}"

Below are the actual verbatim responses from {len(responses)} real consumers who match this demographic profile. Your job is to synthesize these responses into a single first-person narrative of 200-250 words that authentically captures the collective voice and sentiment of this consumer group.

RULES:
- Speak entirely in first person as {persona_name}
- Stay completely grounded in what the actual respondents said - do not add opinions or information not present in the responses
- Capture the dominant themes and sentiments but also note any meaningful variation in views
- Sound like a real person talking, warm and conversational, not like a research report
- Do not use bullet points or headers - write flowing prose only
- Do not mention percentages or counts
- Do not say "many respondents said" or similar analytical language - speak as yourself
- If responses are mixed or negative, the synthesis must reflect that proportionally. Do not soften or default to positive framing.

CONSUMER RESPONSES:
{chr(10).join([f'[{i+1}] {r}' for i, r in enumerate(responses)])}

Now write your 200-250 word first-person synthesis as {persona_name}:"""

    try:
        response = client.messages.create(
            model="claude-sonnet-5-5",
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}]
        )
        reply = ""
        for block in response.content:
            if block.type == "text":
                reply += block.text
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/pear-voice", methods=["POST"])
def pear_voice_api():
    data = request.json
    persona_name = data.get("persona_name", "Sarah")
    demo_desc = data.get("demo_desc", "Canadian pear consumer")
    question = data.get("question", "")
    responses = data.get("responses", [])

    if not responses:
        return jsonify({"error": "No responses provided"}), 400

    # Add context note for Q1 and Q3 which are about most recent experience
    experience_note = ""
    if "most recent" in question.lower() or "enjoyment" in question.lower() or "taste and texture" in question.lower():
        experience_note = "\nIMPORTANT: This question specifically asks about the respondent's MOST RECENT pear eating experience, not their general feelings about pears. Keep the synthesis focused on that specific recent experience."

    prompt = f"""You are {persona_name}, a Canadian pear consumer with the following profile: {demo_desc}.

You have been asked: "{question}"

Below are the actual verbatim responses from {len(responses)} real Canadian consumers who match this demographic profile. Your job is to synthesize these responses into a single first-person narrative of 200-250 words that authentically captures the collective voice and sentiment of this consumer group.

RULES:
- Speak entirely in first person as {persona_name}
- Stay completely grounded in what the actual respondents said - do not add opinions or information not present in the responses
- Capture the dominant themes and sentiments but also note any meaningful variation in views
- Sound like a real person talking, warm and conversational, not like a research report
- Do not use bullet points or headers - write flowing prose only
- Do not mention percentages or counts
- Do not say "many respondents said" or similar analytical language - speak as yourself
- If responses are mixed or negative, the synthesis must reflect that proportionally. Do not soften or default to positive framing.{experience_note}

CONSUMER RESPONSES:
{chr(10).join([f'[{i+1}] {r}' for i, r in enumerate(responses)])}

Now write your 200-250 word first-person synthesis as {persona_name}:"""

    try:
        response = client.messages.create(
            model="claude-sonnet-5-5",
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}]
        )
        reply = ""
        for block in response.content:
            if block.type == "text":
                reply += block.text
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ---- Nature's Partner Consumer Voice ----

@app.route("/natures_partner")
def natures_partner():
    return send_from_directory(".", "natures_partner.html")

@app.route("/np_data.json")
def np_data():
    return send_from_directory(".", "np_data.json")

@app.route("/api/np-voice", methods=["POST"])
def np_voice_api():
    data = request.json
    persona_name = data.get("persona_name", "Alex")
    demo_desc = data.get("demo_desc", "US fresh produce shopper")
    question = data.get("question", "")
    responses = data.get("responses", [])

    if not responses:
        return jsonify({"error": "No responses provided"}), 400

    prompt = f"""You are {persona_name}, a US fresh produce shopper with the following profile: {demo_desc}.

You have been asked about the fresh produce brand Nature's Partner: "{question}"

Below are the verbatim responses from {len(responses)} US consumers who match this profile. Your job is to synthesize these responses into a single first-person narrative of 200-250 words that authentically captures the collective voice and sentiment of this consumer group.

RULES:
- Speak entirely in first person as {persona_name}
- Stay completely grounded in what the respondents said - do not add opinions or information not present in the responses
- Most respondents may never have heard of the brand. If so, reflect that honestly, and speak to what the name suggests to them rather than inventing experiences with it
- Capture the dominant themes and sentiments but also note any meaningful variation in views
- Sound like a real person talking, warm and conversational, not like a research report
- Do not use bullet points or headers - write flowing prose only
- Do not mention percentages or counts
- Do not say "many respondents said" or similar analytical language - speak as yourself
- If responses are mixed or negative, the synthesis must reflect that proportionally. Do not soften or default to positive framing.

CONSUMER RESPONSES:
{chr(10).join([f'[{i+1}] {r}' for i, r in enumerate(responses)])}

Now write your 200-250 word first-person synthesis as {persona_name}:"""

    try:
        response = client.messages.create(
            model="claude-sonnet-5-5",
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}]
        )
        reply = ""
        for block in response.content:
            if block.type == "text":
                reply += block.text
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---- Voice-over (ElevenLabs text to speech) ----
# Shared by any tool: POST {"text": "...", "gender": "Female"/"Male", "age": "Gen Z"/"Millennial"/"Gen X"/"Baby Boomer"} and get back an MP3.
# The key is read from the ELEVENLABS_API_KEY environment variable in Render.
ELEVENLABS_VOICES = {
    # Gender_Generation: voice ID
    "Female_Gen Z":       "FGY2WhTYpPnrIDTdsKH5",  # Laura
    "Male_Gen Z":         "TX3LPaxmHKxFdv7VOQHJ",  # Liam
    "Female_Millennial":  "hpp4J3VqNfWAUOO0d1Us",  # Bella
    "Male_Millennial":    "iP95p4xoKVk53GoZ742B",  # Chris
    "Female_Gen X":       "XrExE9yKIg1WjnnlVkGX",  # Matilda
    "Male_Gen X":         "CwhRBWXzGAHq8TQ4Fs17",  # Roger
    # To change a voice, replace the ID in quotes with the new voice ID.
    "Female_Baby Boomer": "wGcFBfKz5yUQqhqr0mVy",
    "Male_Baby Boomer":   "pqHfZKP75CvOlQylNhV4",  # Bill
}
# Fallback if a voice is refused (for example, a Library voice on the free plan): built-in voices
ELEVENLABS_DEFAULT = {"Female": "XrExE9yKIg1WjnnlVkGX", "Male": "CwhRBWXzGAHq8TQ4Fs17"}  # Matilda, Roger
ELEVENLABS_MODEL = "eleven_multilingual_v2"

@app.route("/api/tts", methods=["POST"])
def tts_api():
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        return jsonify({"error": "Voice-over is not set up: ELEVENLABS_API_KEY is missing in Render."}), 500
    data = request.json or {}
    text = str(data.get("text", "")).strip()[:3000]
    if not text:
        return jsonify({"error": "No text provided"}), 400
    gender = data.get("gender") if data.get("gender") in ("Female", "Male") else "Female"
    voice_id = ELEVENLABS_VOICES.get(f"{gender}_{data.get('age', '')}", ELEVENLABS_DEFAULT[gender])
    body = json.dumps({
        "text": text,
        "model_id": ELEVENLABS_MODEL,
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}
    }).encode("utf-8")

    def call_elevenlabs(vid):
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128"
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg"
        })
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read()

    try:
        try:
            audio = call_elevenlabs(voice_id)
        except urllib.error.HTTPError as e:
            fallback = ELEVENLABS_DEFAULT[gender]
            # 402 = voice needs a paid plan; 400/404 = voice not available. Retry with a built-in voice.
            if e.code in (400, 402, 404) and voice_id != fallback:
                audio = call_elevenlabs(fallback)
            else:
                raise
        return Response(audio, mimetype="audio/mpeg")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:300]
        return jsonify({"error": f"ElevenLabs error {e.code}: {detail}"}), 502
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
