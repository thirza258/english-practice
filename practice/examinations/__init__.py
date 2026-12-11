"""Full IELTS examination simulator.

The package extends the existing ``practice`` Django app with a separate,
self-contained examination domain: versioned content, server-authoritative
sessions, deterministic scoring, AI-assisted writing and speaking assessment,
persistent history, analytics and adaptive recommendations.
"""

default_app_config = "practice.apps.PracticeConfig"