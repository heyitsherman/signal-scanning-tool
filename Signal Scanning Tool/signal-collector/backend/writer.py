import os
import re
from datetime import datetime
from backend.models import SignalAnalysis, ArticleData

def sanitize_slug(title: str) -> str:
    slug = title.lower()
    slug = re.sub(r'[^a-z0-9\s-]', '', slug)
    slug = re.sub(r'[\s-]+', '-', slug)
    return slug[:60].strip('-')

def write_markdown(article: ArticleData, analysis: SignalAnalysis, output_path: str):
    date_str = datetime.now().strftime("%Y-%m-%d")
    out_dir = os.path.join(output_path, date_str)
    os.makedirs(out_dir, exist_ok=True)
    
    slug = sanitize_slug(analysis.title)
    if not slug:
        slug = f"signal-{int(datetime.now().timestamp())}"
    
    file_path = os.path.join(out_dir, f"{slug}.md")
    
    captured_at = datetime.now().isoformat()
    published_at = article.pub_date or "Unknown"
    source_type = "article" # basic fallback, could be enhanced
    
    keywords_yaml = "\n".join([f"  - {kw}" for kw in analysis.keywords])
    
    summary_bullets = "\n".join([f"- {pt}" for pt in analysis.summary_points])
    why_matters = "\n".join([f"- {pt}" for pt in analysis.why_it_matters])
    first_order = "\n".join([f"- {pt}" for pt in analysis.implications.first_order])
    second_order = "\n".join([f"- {pt}" for pt in analysis.implications.second_order])
    third_order = "\n".join([f"- {pt}" for pt in analysis.implications.third_order])
    uncertainties = "\n".join([f"- {pt}" for pt in analysis.uncertainties])
    
    s = analysis.steeples
    steeples_rows = f"""| Social | {s.Social.score}/10 | {s.Social.reasoning} |
| Technological | {s.Technological.score}/10 | {s.Technological.reasoning} |
| Economic | {s.Economic.score}/10 | {s.Economic.reasoning} |
| Environment | {s.Environment.score}/10 | {s.Environment.reasoning} |
| Political | {s.Political.score}/10 | {s.Political.reasoning} |
| Legal | {s.Legal.score}/10 | {s.Legal.reasoning} |
| Ethical | {s.Ethical.score}/10 | {s.Ethical.reasoning} |
| Security | {s.Security.score}/10 | {s.Security.reasoning} |"""

    keywords_list = " ".join(analysis.keywords)

    md_content = f"""---
title: "{analysis.title}"
source: "{article.source_name}"
url: "{article.url}"
source_type: "{source_type}"
captured_at: "{captured_at}"
published_at: "{published_at}"
keywords: 
{keywords_yaml}
---

# {analysis.title}

## Source
- **Type:** {source_type}
- **Title:** {article.title}
- **URL:** {article.url}
- **Source:** {article.source_name}
- **Captured:** {captured_at}
- **Published:** {published_at}

## Summary
{summary_bullets}

## STEEPLES Analysis
| Domain | Score | Reasoning |
|--------|-------|-----------|
{steeples_rows}

## Why This Matters
{why_matters}

## Implications
**First Order**
{first_order}

**Second Order**
{second_order}

**Third Order**
{third_order}

## Uncertainties & Questions
{uncertainties}

## Commentary
{analysis.commentary}

## Metadata
{keywords_list}
"""

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(md_content)
        
    return file_path
