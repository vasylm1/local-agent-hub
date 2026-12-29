# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a skill is about, guessed from its name and description. The map groups skills by it."""

import re

# A word in the name counts more than one in the description, and the first word most. On a tie the earlier topic wins.
TOPICS = {
    "print3d": r"3d|stl|3mf|openscad|cad|bambu|filament|slic(?:e|es|ing)|printable|print3d",
    "media": r"video|videos|audio|captions?|subtitles?|transcri\w+|animat\w+|film|footage|voiceover|podcast|youtube|hyperframes|motion|image generation",
    "learning": r"language learner|lessons?|vocab\w*|pronunciation|exam|study|speaking|university|lectures?|course",
    "home": r"home assistant|homelab|proxmox|labdeck|n8n|home-assistant|calendar|sensor|containers? on|webhook|smart home|phone",
    "data": r"dax|power query|semantic|sql|dataset|analytics|dashboards?|charts?|notebooks?|jupyter|statistic\w*|data\w*|metrics|snowflake",
    "documents": r"pdf|docx?|word|powerpoint|pptx|xlsx|spreadsheets?|obsidian|markdown|canvas|documentation|notes?|documents?",
    "design": r"design|ui|ux|frontend|css|typography|responsive|accessibility|a11y|landing|brand|visual",
    "marketing": r"marketing|copy|copywriting|seo|campaigns?|ads?|launch|content|social|email|newsletter|sales|pricing|growth|customers?|churn",
    "business": r"ceo|cfo|cto|coo|ciso|board|strategy|finance|financial|budget|hiring|okrs?|stakeholders?|company|compliance|gdpr|iso|fda|mdr|audit|regulatory|quality management|jira|confluence|scrum|roadmap|product manager",
    "check": r"debug\w*|tests?|testing|tdd|review\w*|verif\w+|bugs?|security|secure|vulnerab\w+|audit|triage|diagnos\w+|root causes?|playwright|qa",
    "plan": r"plans?|planning|brainstorm\w*|specs?|spec-driven|requirements|interview|handoff|grill|ideas?|principle|decisions?",
    "ship": r"deploy\w*|release\w*|publish|push|ship|branch|ci|cd|docker|kubernetes|terraform|cloud|aws|azure|gcp|git|devops|infrastructure|monitoring|incident|observability|runbook",
    "ai": r"llm|agents?|prompts?|rag|mcp|claude|openai|codex|skills?|model context|embeddings?|machine learning|ml",
    "build": r"api|code|codebase|backend|full-?stack|database|schema|refactor\w*|architecture|architect|migration|dependency|python|typescript|react|swift|android|app|software|engineer\w*|performance|monorepo",
}
_WORDS = {topic: re.compile(rf"(?<![a-z0-9])(?:{words})(?![a-z0-9])") for topic, words in TOPICS.items()}


def topic(name, description):
    name, text = name.lower().replace("-", " ").replace("_", " "), description.lower()
    best, most = "other", 0
    for key, words in _WORDS.items():
        score = 4 * len(set(words.findall(name))) + len(set(words.findall(text))) + 3 * bool(words.match(name))
        if score > most:
            best, most = key, score
    return best
