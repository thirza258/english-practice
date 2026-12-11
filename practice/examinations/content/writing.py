"""Original IELTS-style Writing tasks with structured visual data."""

from __future__ import annotations


ACADEMIC_TASK_1 = {
    "id": "task1",
    "task_number": 1,
    "kind": "academic_task1",
    "title": "Transport patterns in Branton",
    "prompt": (
        "The chart below shows the percentage of commuters using four modes of "
        "transport in the city of Branton in 2020 and 2024. Summarise the "
        "information by selecting and reporting the main features, and make "
        "comparisons where relevant. Write at least 150 words."
    ),
    "min_words": 150,
    "suggested_minutes": 20,
    "guidance": [
        "Write a clear overview of the most important changes.",
        "Compare the two years and the four modes of transport.",
        "Support the overview with selected figures.",
        "Do not give reasons or opinions in Task 1.",
    ],
    "visual": {
        "type": "grouped_bar",
        "title": "Commuters using each mode of transport in Branton (%)",
        "unit": "%",
        "labels": ["Car", "Bus", "Cycling", "Walking"],
        "series": [
            {"name": "2020", "values": [52, 28, 9, 11]},
            {"name": "2024", "values": [41, 31, 17, 11]},
        ],
    },
    "model_notes": (
        "A strong answer opens with an overview: car use fell while cycling "
        "rose, and bus use increased slightly. Walking stayed unchanged. The "
        "body compares figures accurately without speculation."
    ),
}

GT_TASK_1 = {
    "id": "task1",
    "task_number": 1,
    "kind": "gt_task1",
    "title": "A complaint about a hired bicycle",
    "prompt": (
        "You recently hired a bicycle from a shop for a weekend trip. You were "
        "unhappy with the condition of the bicycle. Write a letter to the shop "
        "manager. In your letter:\n"
        "- describe the problems with the bicycle\n"
        "- explain what happened during your trip\n"
        "- say what you would like the manager to do\n\n"
        "Write at least 150 words. Begin your letter 'Dear Sir or Madam,' and "
        "do not write any addresses."
    ),
    "min_words": 150,
    "suggested_minutes": 20,
    "guidance": [
        "Use a polite but clear tone throughout.",
        "Cover all three bullet points.",
        "Give specific details rather than a general complaint.",
        "End with a clear request and a suitable closing.",
    ],
    "visual": None,
    "model_notes": (
        "A strong letter states the purpose immediately, describes the faults "
        "with concrete detail, explains the consequence for the trip, and asks "
        "for a specific remedy such as a refund or partial refund."
    ),
}

ACADEMIC_TASK_2 = {
    "id": "task2",
    "task_number": 2,
    "kind": "task2",
    "title": "Public transport or new roads",
    "prompt": (
        "Some people believe that governments should invest more money in "
        "public transport than in building new roads. To what extent do you "
        "agree or disagree with this view? Give reasons for your answer and "
        "include any relevant examples from your own knowledge or experience. "
        "Write at least 250 words."
    ),
    "min_words": 250,
    "suggested_minutes": 40,
    "guidance": [
        "State your position clearly in the introduction.",
        "Develop each main point with a reason and a specific example.",
        "Acknowledge the strongest opposing argument before responding to it.",
        "Reach a clear conclusion that follows from your argument.",
    ],
    "visual": None,
    "model_notes": (
        "A strong essay might argue that public transport deserves priority "
        "because it moves more people per pound invested, reduces congestion "
        "and lowers emissions, while acknowledging that roads remain necessary "
        "for some journeys. The conclusion should weigh both sides."
    ),
}

GT_TASK_2 = {
    "id": "task2",
    "task_number": 2,
    "kind": "task2",
    "title": "Practical skills at school",
    "prompt": (
        "Some people think that schools should teach practical skills such as "
        "cooking and managing money alongside academic subjects. Others believe "
        "that academic subjects should remain the main focus. Discuss both "
        "views and give your own opinion. Give reasons for your answer and "
        "include any relevant examples from your own knowledge or experience. "
        "Write at least 250 words."
    ),
    "min_words": 250,
    "suggested_minutes": 40,
    "guidance": [
        "Discuss both views before giving your own opinion.",
        "Use a clear paragraph for each view.",
        "Support your opinion with a practical example.",
        "Keep the discussion balanced and avoid repeating the same point.",
    ],
    "visual": None,
    "model_notes": (
        "A strong response explains why practical skills matter for independent "
        "living, why academic depth matters for further study, and then offers "
        "a reasoned position, for example that both should be timetabled "
        "without reducing the time given to core literacy and numeracy."
    ),
}


def academic_writing_section() -> dict:
    return {
        "key": "writing",
        "skill": "writing",
        "title": "Writing",
        "duration_minutes": 60,
        "instructions": (
            "You have 60 minutes to complete two tasks. Task 1 should take "
            "about 20 minutes and Task 2 about 40 minutes. Both answers must "
            "be your own work. Your responses are saved automatically and are "
            "assessed against the four IELTS writing criteria."
        ),
        "content": {
            "total_minutes": 60,
            "tasks": [ACADEMIC_TASK_1, ACADEMIC_TASK_2],
        },
        "groups": [],
    }


def general_writing_section() -> dict:
    return {
        "key": "writing",
        "skill": "writing",
        "title": "Writing",
        "duration_minutes": 60,
        "instructions": (
            "You have 60 minutes to complete two tasks. Task 1 is a letter of "
            "at least 150 words; Task 2 is an essay of at least 250 words. "
            "Your responses are saved automatically and are assessed against "
            "the four IELTS writing criteria."
        ),
        "content": {
            "total_minutes": 60,
            "tasks": [GT_TASK_1, GT_TASK_2],
        },
        "groups": [],
    }