import os
import json
from anthropic import Anthropic
from backend.models import ArticleData, SignalAnalysis
from backend.logger import app_logger

def get_client() -> Anthropic:
    return Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

def extract_json_from_response(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            try:
                return json.loads(text[start:end+1])
            except json.JSONDecodeError:
                pass
    raise ValueError("Failed to extract JSON from model response")

def call_model_with_json_retry(model_name: str, system_prompt: str, user_prompt: str, url: str, max_tokens: int) -> dict:
    client = get_client()
    for attempt in range(2):
        try:
            response = client.messages.create(
                model=model_name,
                max_tokens=max_tokens,
                temperature=0.2,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}]
            )
            content = response.content[0].text
            return extract_json_from_response(content)
        except Exception as e:
            if attempt == 1:
                app_logger.add("error", f"LLM error for {url} after retry: {e}")
                raise e
            app_logger.add("info", f"Retrying LLM for {url} due to error: {e}")
    return {}

def run_pass_1_relevance_check(article: ArticleData, focus_criteria: str, model_name: str, mock_mode: bool = False) -> tuple[bool, str]:
    if mock_mode:
        app_logger.add("info", f"[MOCK] Simulated AI relevance check for {article.title}")
        import time
        time.sleep(1)
        return True, "Mock mode: Auto-accepting article for test."
        
    system_prompt = (
        "You are a relevance filter for a foresight signal collection system. "
        "You will be given the focus criteria for this collection and a short "
        "article excerpt. Your job is to decide whether this article is worth "
        "collecting as a signal. Respond only in JSON."
    )
    
    excerpt = " ".join(article.body_text.split()[:300])
    
    user_prompt = f"""--- COLLECTION FOCUS ---
{focus_criteria}

--- ARTICLE ---
Title: {article.title}
Source: {article.source_name}
Excerpt: {excerpt}

--- TASK ---
Is this article relevant to the collection focus above?
Respond with only this JSON and nothing else:
{{
  "relevant": true or false,
  "reason": "one sentence explanation"
}}
"""
    try:
        data = call_model_with_json_retry(model_name, system_prompt, user_prompt, article.url, max_tokens=200)
        return data.get("relevant", False), data.get("reason", "")
    except Exception:
        return False, "Failed to parse API response"

def run_pass_2_full_analysis(article: ArticleData, focus_criteria: str, model_name: str, mock_mode: bool = False) -> SignalAnalysis:
    if mock_mode:
        app_logger.add("info", f"[MOCK] Simulated AI full analysis for {article.title}")
        import time
        time.sleep(2)
        return SignalAnalysis(
            title=f"MOCK SIGNAL: {article.title}",
            summary_points=["This is a mock summary point for testing offline without invoking full API credits.", "Another mock bullet point."],
            steeples={
                "Social": {"score": 8, "reasoning": "Mock social logic"},
                "Technological": {"score": 9, "reasoning": "Mock tech logic"},
                "Economic": {"score": 5, "reasoning": "Mock economic logic"},
                "Environment": {"score": 3, "reasoning": "Mock environment logic"},
                "Political": {"score": 7, "reasoning": "Mock political logic"},
                "Legal": {"score": 6, "reasoning": "Mock legal logic"},
                "Ethical": {"score": 8, "reasoning": "Mock ethical logic"},
                "Security": {"score": 4, "reasoning": "Mock security logic"}
            },
            why_it_matters=["Mock why it matters 1", "Mock why it matters 2"],
            implications={
                "first_order": ["First order effect mock"],
                "second_order": ["Second order effect mock"],
                "third_order": ["Third order effect mock"]
            },
            uncertainties=["What if the API tokens were free?"],
            commentary="This is a mock commentary. The offline testing feature successfully parsed the scraper, bypassed the LLM calls locally, and wrote valid struct output back to disk.",
            keywords=["#mock", "#offline-test"]
        )
    system_prompt = (
        "You are an expert foresight analyst. You collect and analyse weak "
        "signals for anticipatory governance and strategic foresight purposes. "
        "You think in systems, implications, and futures. Be analytical, "
        "specific, and intellectually honest. Avoid generic observations."
    )

    user_prompt = f"""--- COLLECTION FOCUS ---
{focus_criteria}

--- ARTICLE ---
Title: {article.title}
Source: {article.source_name}
URL: {article.url}
Publication date: {article.pub_date}
Full text:
{article.body_text}

--- TASK ---
Produce a complete signal analysis in the following JSON format and nothing else:

{{
  "title": "signal title (can be the article title or a sharper foresight-framed version)",
  "summary_points": ["point 1", "point 2", "point 3"],
  "steeples": {{
    "Social":        {{"score": 5, "reasoning": "..."}},
    "Technological": {{"score": 5, "reasoning": "..."}},
    "Economic":      {{"score": 5, "reasoning": "..."}},
    "Environment":   {{"score": 5, "reasoning": "..."}},
    "Political":     {{"score": 5, "reasoning": "..."}},
    "Legal":         {{"score": 5, "reasoning": "..."}},
    "Ethical":       {{"score": 5, "reasoning": "..."}},
    "Security":      {{"score": 5, "reasoning": "..."}}
  }},
  "why_it_matters": ["point 1", "point 2", "point 3"],
  "implications": {{
    "first_order":  ["implication 1", "implication 2", "implication 3"],
    "second_order": ["implication 1", "implication 2", "implication 3"],
    "third_order":  ["implication 1", "implication 2", "implication 3"]
  }},
  "uncertainties": ["question 1", "question 2", "question 3"],
  "commentary": "2-3 paragraph personal commentary from the analyst perspective...",
  "keywords": ["#keyword1", "#keyword2", "#keyword3", "#keyword4", "#keyword5"]
}}
"""
    data = call_model_with_json_retry(model_name, system_prompt, user_prompt, article.url, max_tokens=2500)
    return SignalAnalysis(**data)
