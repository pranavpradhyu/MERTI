"""AI layer: everything that scores answers or talks to a language model.

  llm.py          LLM client (Groq free tier / Anthropic), stdlib only
  interviewer.py  AI interviewer: questions, follow-ups, answer scoring (LLM + fallback)
  scoring.py      transparent rule-based scoring for written + interview answers
  email_assist.py template-based email drafting / polishing
"""
