"""Original IELTS-style Speaking examination content."""

from __future__ import annotations


SPEAKING_PARTS = [
    {
        "part": 1,
        "title": "Introduction and interview",
        "duration_minutes": 5,
        "instructions": "The examiner will ask you about familiar topics. Answer each question fully and give reasons or examples.",
        "questions": [
            {"id": "p1q1", "text": "Let's talk about where you live. Do you live in a house or an apartment?", "follow_ups": ["What do you like most about it?", "Would you like to move somewhere else in the future?"]},
            {"id": "p1q2", "text": "Now let's talk about work or study. Do you work or are you a student?", "follow_ups": ["What do you enjoy most about it?", "What would you like to change about it?"]},
            {"id": "p1q3", "text": "Let's move on to free time. What do you usually do in your free time?", "follow_ups": ["Has this changed since you were a child?", "Do you prefer to spend free time alone or with other people?"]},
            {"id": "p1q4", "text": "Let's talk about food. Do you enjoy cooking?", "follow_ups": ["What kind of food do you like to eat?", "Is there a dish that is special in your family?"]},
            {"id": "p1q5", "text": "Finally, let's talk about travel. How often do you travel to new places?", "follow_ups": ["What do you like about travelling?", "Do you prefer short trips or long holidays?"]},
        ],
    },
    {
        "part": 2,
        "title": "Individual long turn",
        "duration_minutes": 4,
        "preparation_seconds": 60,
        "speaking_seconds": 120,
        "instructions": (
            "The examiner will give you a cue card and one minute to prepare. "
            "You may make notes. Then speak for one to two minutes. The "
            "examiner will ask one or two follow-up questions afterwards."
        ),
        "cue_card": {
            "topic": "Describe a place you like to visit to relax.",
            "bullets": [
                "where the place is",
                "how often you go there",
                "what you do there",
                "and explain why this place helps you relax.",
            ],
            "notes_hint": "You have one minute to make notes. You should speak for between one and two minutes.",
            "follow_up": "Do you think you will visit this place more often in the future?",
        },
        "questions": [],
    },
    {
        "part": 3,
        "title": "Discussion",
        "duration_minutes": 5,
        "instructions": "The examiner will ask more abstract questions connected to the Part 2 topic. Give developed answers and explain your ideas.",
        "questions": [
            {"id": "p3q1", "text": "Why do you think people need places to relax in modern cities?", "follow_ups": ["Has the need for relaxation changed in recent years?"]},
            {"id": "p3q2", "text": "Do you think public spaces should be designed mainly for leisure or mainly for work and transport?", "follow_ups": ["Who should pay for these spaces?"]},
            {"id": "p3q3", "text": "Some people say that taking long holidays is better than taking several short breaks. What do you think?", "follow_ups": ["What effect do holidays have on people's productivity?"]},
            {"id": "p3q4", "text": "How has technology changed the way people relax?", "follow_ups": ["Are these changes mostly positive or negative?"]},
            {"id": "p3q5", "text": "Should schools teach young people how to manage stress and rest well?", "follow_ups": ["What role should families play?"]},
        ],
    },
]


def speaking_section() -> dict:
    return {
        "key": "speaking",
        "skill": "speaking",
        "title": "Speaking",
        "duration_minutes": 14,
        "instructions": (
            "The speaking examination has three parts and lasts 11-14 minutes. "
            "It is recorded so that you can review your responses. Your "
            "transcript and four-criterion feedback are available after "
            "submission. In recorded mode, the examiner's questions are "
            "presented in order and you record each answer yourself."
        ),
        "content": {
            "parts": SPEAKING_PARTS,
            "total_minutes": 14,
            "recording_min_seconds": 20,
            "recording_max_seconds": 150,
            "transcript_source": "browser_speech_recognition_or_manual",
        },
        "groups": [],
    }