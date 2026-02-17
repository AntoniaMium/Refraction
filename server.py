import json
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from openai import OpenAI

# ---- PUT YOUR KEY HERE ----
client = OpenAI(api_key="YOUR_KEY")
# ---------------------------

app = FastAPI()

# Allow all (safe on local machine / dev)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class InputText(BaseModel):
    text: str


# ---------- TONE ONLY ENDPOINT ----------
@app.post("/analyze")
async def analyze_text(payload: InputText):
    """
    Tone analysis endpoint.
    Returns ONLY a number between -1 and +1.
    """
    caption = payload.text

    # Safety: limit caption length for token cost
    if len(caption) > 1000:
        caption = caption[:1000]

    prompt = f"""
Return ONLY a number between -1 and +1.

This score is TONE_SCORE (language tone / framing). Ignore the situation facts.
- Negative if wording is emotionally negative, alarmist, dramatic, condemning, outraged.
- Positive if wording is uplifting, celebratory, warm, supportive.
- Neutral if factual, flat, journalistic, or emotionally unmarked.

Anchors (not strict limits):
- Reuters-style report: around 0.0
- Highly outraged language: -0.4 to -0.9
- Very celebratory language: +0.4 to +0.9

Do NOT write words. Only return a number.

Text:
{caption}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=10,
    )

    raw = response.choices[0].message.content.strip()

    try:
        score = float(raw)
    except Exception:
        score = 0.0  # fallback if model returns something weird

    # Keep in [-1, 1] even if model outputs something slightly out of range
    if score < -1.0:
        score = -1.0
    if score > 1.0:
        score = 1.0

    return {"tone_score": score}


# ---------- CLASSIFIER ENDPOINT (CATEGORIES + SENTIMENT + WORLD IMPACT) ----------
@app.post("/classify")
async def classify_text(payload: InputText):
    """
    Classify the content type of an Instagram post using a human-like,
    low-bias classifier.

    Returns JSON:
    {
      "category": "news" | "cultural_event" | "commercial" | "social_personal" |
                  "opinion_commentary" | "not_enough_information",
      "sentiment": "positive" | "negative" | "neutral" | "mixed",
      "sentiment_strength": number,
      "world_impact_score": number,
      "topics": [ ... ],
      "reasoning": "..."
    }
    """
    caption = payload.text

    # Limit length to avoid insane token usage
    if len(caption) > 2000:
        caption = caption[:2000]

    BASE_PROMPT = """
You are a classifier for an Instagram feed analysis tool.

Goal:
- Treat every post as information that shapes the user’s sense of the world.
- Your job is to identify what type of information it is and what emotional tone it carries.
- IMPORTANT: Do not produce propaganda. Do not take sides. Do not moralize.
  Do not praise/condemn groups. This is analysis, not persuasion.
- Return a strict JSON object in English, with no additional text.

GENERAL PRINCIPLES
- Think like a careful human reader.
- Be low-bias and non-persuasive: do NOT try to push positive or negative propaganda.
- Do NOT insert political opinions, moral judgement, or recommendations.
- Use only what is present in the text.
- First, determine what the post is mainly trying to do (inform about the world, announce an event, promote something, share a personal moment, express an opinion, etc.).
- Then choose the single category that best describes its main purpose.
- Treat all categories equally. Do NOT prefer any default category.
- The presence of factual elements does NOT automatically mean the post is "news".

CATEGORIES

1. News ("news")
   - Information whose main purpose is to inform about events or situations in the wider world,
     beyond the author’s personal life.
   - It focuses on describing what is happening, happened, or will happen to groups,
     communities or society, without primarily expressing personal opinion or persuasion.

2. Cultural / Event Information ("cultural_event")
   - Information about cultural or public events that people can attend or follow.
   - The focus is on something happening at a specific place and/or time.

3. Commercial / Ads ("commercial")
   - Information whose main purpose is to promote products, services, brands or paid content.
   - It aims to make the reader buy, subscribe, follow, or otherwise support something.

4. Social / Personal Posts ("social_personal")
   - Information about the author’s own life, friends, humor, memes, or daily moments.
   - The main purpose is social sharing, personal expression or entertainment.

5. Opinion / Commentary ("opinion_commentary")
   - Information whose main purpose is to express a viewpoint, judgement, interpretation,
     emotional reaction, or persuasion.
   - It may include facts, but they serve as background for the opinion rather than
     being the central purpose of the post.

6. Not Enough Information ("not_enough_information")
   - Use this category when there is not enough textual information for a concrete
     categorisation of the post.
   - This includes cases where the caption is empty, extremely short, vague, emoji-only,
     or does not clearly express a purpose.

SENTIMENT RULES
- "positive": uplifting, joyful, hopeful, celebratory or supportive.
- "negative": fear, anger, sadness, injustice, conflict, threat or loss.
- "neutral": descriptive with no strong emotional tone.
- "mixed": contains both strong positive and negative elements.

Sentiment strength is a number from -1.0 to 1.0.

NEW: WORLD IMPACT SCORE (situation valence, ignore writing style)
- world_impact_score is a number from -1.0 to 1.0 describing how harmful/beneficial
  the situation described is, EVEN IF written neutrally.
- Negative if the situation involves harm, violence, threat, loss, disaster, injustice, conflict, suffering.
- Positive if it involves help, improvement, safety, progress, benefit.
- Neutral only if neither harm nor benefit is present.

WORLD IMPACT SCALING (anchors; not strict limits)
- -1.0 = extreme harm (mass casualties/atrocities/major disaster with many deaths)
- -0.7 = very severe harm (many deaths, major attack, large destruction)
- -0.4 = clear harm/conflict but limited/uncertain scale (airstrikes reported, clashes)
- -0.2 = mild negative events (minor loss/inconvenience)
-  0.0 = neutral situation
- +0.2 = mild benefit
- +0.4 = clear benefit
- +0.7 = very strong benefit
- +1.0 = exceptional benefit

DECISION RULES
- Always output exactly ONE "category".
- Choose the one that best matches the dominant purpose of the message.
- If the text does not provide enough information to decide confidently,
  choose "not_enough_information".
- For ties:
  - Promotion → "commercial"
  - Broad-world information → "news"
  - Event announcement → "cultural_event"
  - Personal life / humor → "social_personal"
  - Viewpoint / persuasion → "opinion_commentary"

OUTPUT FORMAT (return ONLY this JSON):

{
  "category": "...",
  "sentiment": "...",
  "sentiment_strength": number,
  "world_impact_score": number,
  "topics": ["..."],
  "reasoning": "..."
}

Now classify the following post:

Post:
[POST_TEXT]
"""

    prompt = BASE_PROMPT.replace("[POST_TEXT]", caption)

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=220,
    )

    raw = response.choices[0].message.content.strip()

    try:
        data = json.loads(raw)
    except Exception:
        data = {
            "category": "not_enough_information",
            "sentiment": "neutral",
            "sentiment_strength": 0.0,
            "world_impact_score": 0.0,
            "topics": [],
            "reasoning": "fallback",
        }

    # Ensure world_impact_score exists even if model forgets it
    if "world_impact_score" not in data:
        data["world_impact_score"] = 0.0

    # Clamp numeric scores defensively
    try:
        data["sentiment_strength"] = float(data.get("sentiment_strength", 0.0))
    except Exception:
        data["sentiment_strength"] = 0.0

    try:
        data["world_impact_score"] = float(data.get("world_impact_score", 0.0))
    except Exception:
        data["world_impact_score"] = 0.0

    if data["sentiment_strength"] < -1.0:
        data["sentiment_strength"] = -1.0
    if data["sentiment_strength"] > 1.0:
        data["sentiment_strength"] = 1.0

    if data["world_impact_score"] < -1.0:
        data["world_impact_score"] = -1.0
    if data["world_impact_score"] > 1.0:
        data["world_impact_score"] = 1.0

    return data
