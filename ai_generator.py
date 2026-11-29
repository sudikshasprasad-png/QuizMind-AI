import json
import os
import random
import re
import requests
from dotenv import load_dotenv

load_dotenv()

VALID_DIFFICULTIES = {"Easy", "Medium", "Hard"}
VALID_QUESTION_TYPES = {"MCQ", "True/False", "Mixed"}

# Clean educational SVG figures (light blue & white palette)
_SVG_ER_SCHEMA = """<svg viewBox="0 0 460 190" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Relational schema diagram">
  <rect width="460" height="190" rx="12" fill="#f8fbff"/>
  <rect x="20" y="28" width="175" height="132" rx="10" fill="#ffffff" stroke="#0ea5e9" stroke-width="2"/>
  <rect x="20" y="28" width="175" height="32" rx="10" fill="#0284c7"/>
  <text x="107" y="49" text-anchor="middle" fill="#ffffff" font-family="sans-serif" font-size="13" font-weight="700">STUDENTS</text>
  <text x="34" y="82" fill="#0f172a" font-family="sans-serif" font-size="12" font-weight="700">PK  student_id (INT)</text>
  <text x="34" y="106" fill="#334155" font-family="sans-serif" font-size="12">    student_name (VARCHAR)</text>
  <text x="34" y="130" fill="#0284c7" font-family="sans-serif" font-size="12" font-weight="700">FK  dept_id (INT)</text>
  <rect x="265" y="38" width="175" height="110" rx="10" fill="#ffffff" stroke="#0ea5e9" stroke-width="2"/>
  <rect x="265" y="38" width="175" height="32" rx="10" fill="#0284c7"/>
  <text x="352" y="59" text-anchor="middle" fill="#ffffff" font-family="sans-serif" font-size="13" font-weight="700">DEPARTMENTS</text>
  <text x="279" y="92" fill="#0f172a" font-family="sans-serif" font-size="12" font-weight="700">PK  dept_id (INT)</text>
  <text x="279" y="116" fill="#334155" font-family="sans-serif" font-size="12">    dept_name (VARCHAR)</text>
  <line x1="195" y1="126" x2="265" y2="88" stroke="#0284c7" stroke-width="2.5"/>
  <circle cx="265" cy="88" r="4.5" fill="#0284c7"/>
  <text x="230" y="100" text-anchor="middle" fill="#0369a1" font-family="sans-serif" font-size="11" font-weight="700">N : 1</text>
</svg>"""

_SVG_BST = """<svg viewBox="0 0 420 200" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Binary Search Tree diagram">
  <rect width="420" height="200" rx="12" fill="#f8fbff"/>
  <line x1="210" y1="42" x2="120" y2="98" stroke="#38bdf8" stroke-width="2.5"/>
  <line x1="210" y1="42" x2="300" y2="98" stroke="#38bdf8" stroke-width="2.5"/>
  <line x1="120" y1="98" x2="72" y2="156" stroke="#38bdf8" stroke-width="2.5"/>
  <line x1="120" y1="98" x2="168" y2="156" stroke="#38bdf8" stroke-width="2.5"/>
  <circle cx="210" cy="42" r="21" fill="#0284c7"/>
  <text x="210" y="47" text-anchor="middle" fill="#ffffff" font-family="sans-serif" font-size="14" font-weight="700">50</text>
  <circle cx="120" cy="98" r="20" fill="#e0f2fe" stroke="#0284c7" stroke-width="2"/>
  <text x="120" y="103" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="14" font-weight="700">30</text>
  <circle cx="300" cy="98" r="20" fill="#e0f2fe" stroke="#0284c7" stroke-width="2"/>
  <text x="300" y="103" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="14" font-weight="700">70</text>
  <circle cx="72" cy="156" r="19" fill="#ffffff" stroke="#0ea5e9" stroke-width="2"/>
  <text x="72" y="161" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="13" font-weight="700">20</text>
  <circle cx="168" cy="156" r="19" fill="#ffffff" stroke="#0ea5e9" stroke-width="2"/>
  <text x="168" y="161" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="13" font-weight="700">40</text>
</svg>"""

_SVG_HTTP_FLOW = """<svg viewBox="0 0 460 175" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Client server HTTP flow">
  <rect width="460" height="175" rx="12" fill="#f8fbff"/>
  <rect x="26" y="48" width="118" height="78" rx="10" fill="#ffffff" stroke="#0284c7" stroke-width="2"/>
  <text x="85" y="84" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="13" font-weight="700">Browser</text>
  <text x="85" y="104" text-anchor="middle" fill="#64748b" font-family="sans-serif" font-size="11">(Client)</text>
  <rect x="316" y="48" width="118" height="78" rx="10" fill="#e0f2fe" stroke="#0284c7" stroke-width="2"/>
  <text x="375" y="84" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="13" font-weight="700">API Server</text>
  <text x="375" y="104" text-anchor="middle" fill="#0369a1" font-family="sans-serif" font-size="11">(Backend)</text>
  <line x1="144" y1="70" x2="310" y2="70" stroke="#0284c7" stroke-width="2.5"/>
  <polygon points="316,70 304,64 304,76" fill="#0284c7"/>
  <text x="230" y="61" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="11" font-weight="700">POST /api/users</text>
  <line x1="316" y1="106" x2="150" y2="106" stroke="#0ea5e9" stroke-width="2.5" stroke-dasharray="5,4"/>
  <polygon points="144,106 156,100 156,112" fill="#0ea5e9"/>
  <text x="230" y="126" text-anchor="middle" fill="#0369a1" font-family="sans-serif" font-size="11" font-weight="700">Status: 201 Created</text>
</svg>"""

_SVG_RIGHT_TRIANGLE = """<svg viewBox="0 0 420 200" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Right triangle ABC">
  <rect width="420" height="200" rx="12" fill="#f8fbff"/>
  <polygon points="110,40 110,155 300,155" fill="#e0f2fe" stroke="#0284c7" stroke-width="2.5"/>
  <rect x="110" y="137" width="18" height="18" fill="none" stroke="#0284c7" stroke-width="2"/>
  <text x="95" y="36" fill="#0f172a" font-family="sans-serif" font-size="13" font-weight="700">A</text>
  <text x="93" y="168" fill="#0f172a" font-family="sans-serif" font-size="13" font-weight="700">B</text>
  <text x="307" y="168" fill="#0f172a" font-family="sans-serif" font-size="13" font-weight="700">C</text>
  <text x="72" y="102" fill="#0369a1" font-family="sans-serif" font-size="13" font-weight="700">3 cm</text>
  <text x="205" y="176" text-anchor="middle" fill="#0369a1" font-family="sans-serif" font-size="13" font-weight="700">4 cm</text>
  <text x="220" y="88" fill="#0f172a" font-family="sans-serif" font-size="13" font-weight="700">AC = ?</text>
</svg>"""

_SVG_BAR_CHART = """<svg viewBox="0 0 440 195" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Sample study accuracy bar chart">
  <rect width="440" height="195" rx="12" fill="#f8fbff"/>
  <line x1="60" y1="150" x2="395" y2="150" stroke="#64748b" stroke-width="2"/>
  <line x1="60" y1="28" x2="60" y2="150" stroke="#64748b" stroke-width="2"/>
  <text x="48" y="153" text-anchor="end" fill="#64748b" font-family="sans-serif" font-size="10">0</text>
  <text x="48" y="95" text-anchor="end" fill="#64748b" font-family="sans-serif" font-size="10">50</text>
  <text x="48" y="38" text-anchor="end" fill="#64748b" font-family="sans-serif" font-size="10">100</text>
  <rect x="92" y="78" width="52" height="72" rx="6" fill="#7dd3fc"/>
  <text x="118" y="71" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="11" font-weight="700">60%</text>
  <text x="118" y="170" text-anchor="middle" fill="#334155" font-family="sans-serif" font-size="11">Week 1</text>
  <rect x="192" y="54" width="52" height="96" rx="6" fill="#0ea5e9"/>
  <text x="218" y="47" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="11" font-weight="700">80%</text>
  <text x="218" y="170" text-anchor="middle" fill="#334155" font-family="sans-serif" font-size="11">Week 2</text>
  <rect x="292" y="42" width="52" height="108" rx="6" fill="#0284c7"/>
  <text x="318" y="35" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="11" font-weight="700">90%</text>
  <text x="318" y="170" text-anchor="middle" fill="#334155" font-family="sans-serif" font-size="11">Week 3</text>
</svg>"""

_SVG_PROCESS_PIPELINE = """<svg viewBox="0 0 460 155" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Structured problem solving pipeline">
  <rect width="460" height="155" rx="12" fill="#f8fbff"/>
  <rect x="20" y="48" width="90" height="58" rx="10" fill="#e0f2fe" stroke="#0ea5e9" stroke-width="2"/>
  <text x="65" y="81" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="12" font-weight="700">1. Inputs</text>
  <rect x="132" y="48" width="90" height="58" rx="10" fill="#ffffff" stroke="#0ea5e9" stroke-width="2"/>
  <text x="177" y="81" text-anchor="middle" fill="#0f172a" font-family="sans-serif" font-size="12" font-weight="700">2. Analysis</text>
  <rect x="244" y="48" width="94" height="58" rx="10" fill="#e0f2fe" stroke="#0284c7" stroke-width="2"/>
  <text x="291" y="81" text-anchor="middle" fill="#0369a1" font-family="sans-serif" font-size="12" font-weight="700">3. Validation</text>
  <rect x="360" y="48" width="80" height="58" rx="10" fill="#0284c7"/>
  <text x="400" y="81" text-anchor="middle" fill="#ffffff" font-family="sans-serif" font-size="12" font-weight="700">4. Output</text>
  <line x1="110" y1="77" x2="128" y2="77" stroke="#0284c7" stroke-width="2"/>
  <line x1="222" y1="77" x2="240" y2="77" stroke="#0284c7" stroke-width="2"/>
  <line x1="338" y1="77" x2="356" y2="77" stroke="#0284c7" stroke-width="2"/>
</svg>"""

# Built-in topic knowledge base used only when AI_API_KEY is not configured
_BUILTIN_TOPIC_BANK = {
    "database": [
        {
            "question": "In the schema diagram shown below, which column in STUDENTS acts as the foreign key referencing DEPARTMENTS?",
            "question_type": "MCQ",
            "options": {
                "A": "student_id",
                "B": "student_name",
                "C": "dept_id",
                "D": "dept_name",
            },
            "answer": "C",
            "explanation": "dept_id in STUDENTS references the primary key dept_id in DEPARTMENTS to enforce referential integrity.",
            "figure_svg": _SVG_ER_SCHEMA,
            "figure_caption": "Figure: Relational Schema (STUDENTS and DEPARTMENTS)",
        },
        {
            "question": "Which SQL command is used to remove all rows from a table without deleting the table structure?",
            "question_type": "MCQ",
            "options": {
                "A": "DROP TABLE",
                "B": "TRUNCATE TABLE",
                "C": "ALTER TABLE",
                "D": "REMOVE ALL",
            },
            "answer": "B",
            "explanation": "TRUNCATE TABLE removes all rows quickly while keeping the table schema intact, whereas DROP removes the table itself.",
        },
        {
            "question": "Third Normal Form (3NF) eliminates transitive dependencies between non-key attributes.",
            "question_type": "True/False",
            "options": {"A": "True", "B": "False"},
            "answer": "A",
            "explanation": "A table is in 3NF when it is in 2NF and every non-prime attribute depends only on candidate keys, not on other non-key attributes.",
        },
        {
            "question": "Which ACID property guarantees that a committed transaction persists even after a power failure?",
            "question_type": "MCQ",
            "options": {
                "A": "Atomicity",
                "B": "Consistency",
                "C": "Isolation",
                "D": "Durability",
            },
            "answer": "D",
            "explanation": "Durability ensures committed transaction changes are saved permanently to non-volatile storage.",
        },
        {
            "question": "Based on the schema diagram below, one department can have many students (1:N relationship).",
            "question_type": "True/False",
            "options": {"A": "True", "B": "False"},
            "answer": "A",
            "explanation": "The N : 1 connector from STUDENTS to DEPARTMENTS means multiple student rows can reference the same dept_id.",
            "figure_svg": _SVG_ER_SCHEMA,
            "figure_caption": "Figure: Cardinality between STUDENTS and DEPARTMENTS",
        },
    ],
    "python": [
        {
            "question": "Based on the Binary Search Tree figure below, what is the inorder traversal (Left, Root, Right) of the nodes?",
            "question_type": "MCQ",
            "options": {
                "A": "50, 30, 20, 40, 70",
                "B": "20, 30, 40, 50, 70",
                "C": "20, 40, 30, 70, 50",
                "D": "70, 50, 40, 30, 20",
            },
            "answer": "B",
            "explanation": "Inorder traversal of a Binary Search Tree visits nodes in sorted ascending order: 20, 30, 40, 50, 70.",
            "figure_svg": _SVG_BST,
            "figure_caption": "Figure: Binary Search Tree with root 50",
        },
        {
            "question": "Which built-in Python data structure is mutable and preserves insertion order?",
            "question_type": "MCQ",
            "options": {
                "A": "tuple",
                "B": "frozenset",
                "C": "list",
                "D": "str",
            },
            "answer": "C",
            "explanation": "Lists are mutable sequences that preserve element order, whereas tuples, strings, and frozensets are immutable.",
        },
        {
            "question": "What keyword is used in Python to define a generator function?",
            "question_type": "MCQ",
            "options": {
                "A": "return",
                "B": "yield",
                "C": "async",
                "D": "lambda",
            },
            "answer": "B",
            "explanation": "Using yield inside a function turns it into a generator that produces items lazily one at a time.",
        },
        {
            "question": "In the Binary Search Tree figure shown below, node 40 is a leaf node.",
            "question_type": "True/False",
            "options": {"A": "True", "B": "False"},
            "answer": "A",
            "explanation": "Node 40 has no left or right children in the diagram, so it is a leaf node.",
            "figure_svg": _SVG_BST,
            "figure_caption": "Figure: Binary Search Tree structure",
        },
        {
            "question": "What does the 'with' statement ensure when opening a file in Python?",
            "question_type": "MCQ",
            "options": {
                "A": "The file is encrypted automatically",
                "B": "The file is closed properly even if an exception occurs",
                "C": "The file is loaded into GPU memory",
                "D": "The file becomes read-only",
            },
            "answer": "B",
            "explanation": "The context manager protocol (__enter__/__exit__) closes the file resource reliably when exiting the block.",
        },
    ],
    "web": [
        {
            "question": "Look at the HTTP request-response diagram below. What does the server's 201 status code indicate?",
            "question_type": "MCQ",
            "options": {
                "A": "Page not found",
                "B": "A new resource was successfully created",
                "C": "Client authentication failed",
                "D": "Response served from browser cache",
            },
            "answer": "B",
            "explanation": "HTTP 201 Created confirms that the POST request succeeded and created a new resource on the server.",
            "figure_svg": _SVG_HTTP_FLOW,
            "figure_caption": "Figure: Client-Server POST Request and Response",
        },
        {
            "question": "HTTPS encrypts data in transit between the browser and the server using TLS.",
            "question_type": "True/False",
            "options": {"A": "True", "B": "False"},
            "answer": "A",
            "explanation": "HTTPS wraps HTTP traffic inside Transport Layer Security (TLS) to provide confidentiality and integrity.",
        },
        {
            "question": "Which CSS layout model is best suited for two-dimensional rows and columns simultaneously?",
            "question_type": "MCQ",
            "options": {
                "A": "CSS Grid",
                "B": "Float",
                "C": "Inline-block",
                "D": "Position sticky",
            },
            "answer": "A",
            "explanation": "CSS Grid handles both rows and columns at the same time, while Flexbox is primarily one-dimensional.",
        },
    ],
    "math": [
        {
            "question": "In the right-angled triangle ABC shown below, what is the length of hypotenuse AC?",
            "question_type": "MCQ",
            "options": {
                "A": "5 cm",
                "B": "6 cm",
                "C": "7 cm",
                "D": "12 cm",
            },
            "answer": "A",
            "explanation": "By the Pythagorean theorem, AC = sqrt(3^2 + 4^2) = sqrt(9 + 16) = sqrt(25) = 5 cm.",
            "figure_svg": _SVG_RIGHT_TRIANGLE,
            "figure_caption": "Figure: Right Triangle ABC with sides 3 cm and 4 cm",
        },
        {
            "question": "In the right triangle ABC shown below, the area of the triangle is 6 cm^2.",
            "question_type": "True/False",
            "options": {"A": "True", "B": "False"},
            "answer": "A",
            "explanation": "Area = (1/2) * base * height = (1/2) * 4 * 3 = 6 cm^2.",
            "figure_svg": _SVG_RIGHT_TRIANGLE,
            "figure_caption": "Figure: Right Triangle ABC",
        },
        {
            "question": "Based on the weekly progress bar chart below, what was the total percentage gain from Week 1 to Week 3?",
            "question_type": "MCQ",
            "options": {
                "A": "10 percentage points",
                "B": "20 percentage points",
                "C": "30 percentage points",
                "D": "40 percentage points",
            },
            "answer": "C",
            "explanation": "Week 1 score is 60% and Week 3 score is 90%, giving an improvement of 90 - 60 = 30 percentage points.",
            "figure_svg": _SVG_BAR_CHART,
            "figure_caption": "Figure: Weekly Accuracy Progress Chart",
        },
    ],
}


def is_live_ai_configured() -> bool:
    key = os.getenv("AI_API_KEY", "").strip()
    return bool(key) and key != "your_api_key_here"


def _sanitize_svg(raw_svg: str | None) -> str | None:
    if not raw_svg:
        return None
    cleaned = str(raw_svg).strip()
    if "<svg" not in cleaned.lower() or "</svg>" not in cleaned.lower():
        return None
    # Strip any unsafe scripts, foreignObject tags, or inline event handlers
    cleaned = re.sub(r"<script[\s\S]*?</script>", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<foreignObject[\s\S]*?</foreignObject>", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\son\w+\s*=\s*(['\"]).*?\1", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"javascript:", "", cleaned, flags=re.IGNORECASE)
    match = re.search(r"<svg[\s\S]*</svg>", cleaned, flags=re.IGNORECASE)
    return match.group(0) if match else None


def _build_prompt(
    topic: str,
    difficulty: str,
    num_questions: int,
    question_type: str,
    source_text: str = None,
    pdf_figures: list = None,
    exclude_questions: list = None,
) -> str:
    if question_type == "MCQ":
        type_instruction = "All questions MUST be Multiple Choice Questions (MCQ) with 4 options (A, B, C, D)."
    elif question_type == "True/False":
        type_instruction = 'All questions MUST be True/False questions with options {"A": "True", "B": "False"} and answer "A" or "B".'
    else:
        type_instruction = (
            'Include a balanced mix of Multiple Choice Questions ("MCQ" with options A, B, C, D) '
            'and True/False questions ("True/False" with options {"A": "True", "B": "False"}).'
        )

    context_block = (
        f"Study Material Content:\n\"\"\"\n{source_text}\n\"\"\""
        if source_text
        else f"Topic: {topic}"
    )

    figures_note = ""
    if pdf_figures:
        figure_list = ", ".join(f"{f['label']}: {f['figure_path']}" for f in pdf_figures)
        figures_note = (
            f"\nExtracted Figures Available from PDF: [{figure_list}]. "
            "When a question refers to one of these PDF figures, set \"figure_path\" to its exact path and set \"figure_svg\" to null."
        )

    exclude_note = ""
    if exclude_questions:
        sample_excluded = "\n".join(f"- {q[:180]}" for q in exclude_questions[:25])
        exclude_note = (
            "\nPreviously Asked Questions (DO NOT repeat, reuse, or closely paraphrase any of these; "
            "focus on different facts, angles, or sections of the material):\n"
            f"{sample_excluded}\n"
        )

    return f"""You are an expert educational assessment designer.
{context_block}{figures_note}{exclude_note}

Difficulty Level: {difficulty}
Number of Questions: {num_questions}
Question Type Requirement: {type_instruction}

When a question involves a diagram, geometry figure, chart, schema, tree, circuit, or process flow where a visual figure helps or is needed to answer the question, include a clean self-contained inline SVG in "figure_svg" (with viewBox="0 0 440 200", readable labels, and WITHOUT giving away the answer) and a short "figure_caption". Otherwise set "figure_svg", "figure_path", and "figure_caption" to null.

Return ONLY a valid JSON array of exactly {num_questions} question objects. Do not wrap in markdown code fences or include extra commentary.
Each object must strictly follow this schema:
{{
  "question": "Clear, unambiguous question text",
  "question_type": "MCQ" or "True/False",
  "options": {{"A": "...", "B": "...", "C": "...", "D": "..."}},
  "answer": "A" (or "B", "C", "D" for MCQ; "A" or "B" for True/False),
  "explanation": "Concise 1-2 sentence educational explanation of why the answer is correct.",
  "figure_svg": "<svg ...>...</svg>" or null,
  "figure_path": "figures/..." or null,
  "figure_caption": "Short figure caption" or null
}}
For True/False questions, options must ONLY have keys "A": "True" and "B": "False".
"""


def _extract_json_array(raw_content: str) -> list:
    cleaned = raw_content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\[[\s\S]*\]", cleaned)
        if not match:
            raise ValueError("AI response did not contain a valid JSON array.")
        parsed = json.loads(match.group(0))

    if isinstance(parsed, dict) and "questions" in parsed:
        parsed = parsed["questions"]
    if not isinstance(parsed, list):
        raise ValueError("AI response JSON must be a list of questions.")
    return parsed


def _normalize_question(item: dict) -> dict:
    q_text = str(item.get("question", "")).strip()
    if not q_text:
        raise ValueError("Question text missing from AI output.")

    raw_type = str(item.get("question_type", "MCQ")).strip()
    q_type = "True/False" if "true" in raw_type.lower() else "MCQ"

    raw_options = item.get("options") or {}
    if q_type == "True/False":
        options = {"A": "True", "B": "False"}
        raw_ans = str(item.get("answer", "A")).strip().upper()
        if raw_ans in {"TRUE", "T", "A"}:
            answer = "A"
        elif raw_ans in {"FALSE", "F", "B"}:
            answer = "B"
        else:
            answer = "A"
    else:
        options = {
            "A": str(raw_options.get("A", "Option A")).strip(),
            "B": str(raw_options.get("B", "Option B")).strip(),
            "C": str(raw_options.get("C", "Option C")).strip(),
            "D": str(raw_options.get("D", "Option D")).strip(),
        }
        raw_ans = str(item.get("answer", "A")).strip().upper()
        answer = raw_ans[0] if raw_ans and raw_ans[0] in {"A", "B", "C", "D"} else "A"

    explanation = str(item.get("explanation", "Review the core concept to verify this answer.")).strip()

    figure_svg = _sanitize_svg(item.get("figure_svg"))
    raw_fig_path = str(item.get("figure_path") or "").strip()
    figure_path = raw_fig_path if raw_fig_path.startswith("figures/") and ".." not in raw_fig_path else None
    raw_caption = item.get("figure_caption")
    figure_caption = str(raw_caption).strip()[:240] if raw_caption else None

    return {
        "question": q_text,
        "question_type": q_type,
        "options": options,
        "answer": answer,
        "explanation": explanation,
        "figure_svg": figure_svg,
        "figure_path": figure_path,
        "figure_caption": figure_caption,
    }


def _call_openai_compatible(prompt: str) -> str:
    api_key = os.getenv("AI_API_KEY", "").strip()
    api_url = os.getenv("AI_API_URL", "https://api.openai.com/v1/chat/completions").strip()
    model = os.getenv("AI_MODEL", "gpt-4o-mini").strip()

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You output strict JSON arrays of quiz questions."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.75,
    }

    response = requests.post(api_url, headers=headers, json=payload, timeout=45)
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]


def _call_gemini(prompt: str) -> str:
    api_key = os.getenv("AI_API_KEY", "").strip()
    model = os.getenv("AI_MODEL", "gemini-2.0-flash").strip()
    api_url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        f"?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.75},
    }
    response = requests.post(api_url, json=payload, timeout=45)
    response.raise_for_status()
    data = response.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _pick_contextual_svg(text: str) -> tuple[str, str] | tuple[None, None]:
    low = text.lower()
    if any(k in low for k in ("sql", "database", "schema", "table", "foreign key", "primary key")):
        return _SVG_ER_SCHEMA, "Figure: Relational Schema Reference"
    if any(k in low for k in ("tree", "node", "binary", "algorithm", "traversal", "data structure")):
        return _SVG_BST, "Figure: Tree Structure Reference"
    if any(k in low for k in ("http", "server", "client", "api", "network", "request")):
        return _SVG_HTTP_FLOW, "Figure: Client-Server Communication Flow"
    if any(k in low for k in ("triangle", "hypotenuse", "geometry", "angle", "pythagor")):
        return _SVG_RIGHT_TRIANGLE, "Figure: Right Triangle ABC"
    if any(k in low for k in ("chart", "percent", "trend", "score", "bar", "graph", "statistics")):
        return _SVG_BAR_CHART, "Figure: Quantitative Comparison Chart"
    return None, None


def _normalize_for_dedupe(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _generate_from_pdf_locally(
    source_text: str,
    difficulty: str,
    num_questions: int,
    question_type: str,
    pdf_figures: list = None,
    exclude_questions: list = None,
) -> list:
    """Create varied, non-repeating comprehension questions from PDF sentences and attach extracted figures."""
    rng = random.SystemRandom()
    exclude_set = {_normalize_for_dedupe(q) for q in (exclude_questions or []) if q}

    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", source_text.replace("\n", " "))
        if 30 <= len(s.strip()) <= 240
    ]
    if not sentences:
        sentences = [chunk.strip() for chunk in source_text.splitlines() if len(chunk.strip()) >= 20]
    if not sentences:
        sentences = [source_text[:180].strip()]

    # Randomize sentence order so re-uploading the same PDF picks fresh passages first
    shuffled_sentences = list(sentences)
    rng.shuffle(shuffled_sentences)

    words = re.findall(r"\b[A-Za-z][A-Za-z0-9\-]{3,}\b", source_text)
    stopwords = {
        "which", "their", "there", "these", "those", "about", "where", "while",
        "would", "could", "should", "through", "between", "within", "using",
        "because", "before", "after", "other", "every", "under", "first",
        "with", "from", "that", "this", "into", "such", "more", "than", "also",
    }
    vocab = []
    seen_vocab = set()
    for w in words:
        lw = w.lower()
        if lw not in stopwords and lw not in seen_vocab:
            seen_vocab.add(lw)
            vocab.append(w)
    if len(vocab) < 8:
        vocab.extend(["system", "process", "structure", "analysis", "concept", "method", "model", "module"])

    pdf_figures = pdf_figures or []
    generated = []
    used_in_batch = set()
    mcq_styles = ["fill_blank", "term_match", "true_statement"]

    def _build_candidate(slot_idx: int, sentence: str, attempt_no: int) -> dict:
        want_tf = (
            question_type == "True/False"
            or (question_type == "Mixed" and (slot_idx + attempt_no) % 2 == 1)
        )

        fig_path = None
        fig_svg = None
        fig_caption = None
        if pdf_figures and slot_idx < len(pdf_figures) * 2 and slot_idx % 2 == 0:
            chosen_fig = pdf_figures[rng.randrange(len(pdf_figures))]
            fig_path = chosen_fig["figure_path"]
            fig_caption = chosen_fig["label"]
        elif slot_idx == 0:
            fig_svg, fig_caption = _pick_contextual_svg(sentence)

        candidates = [
            w for w in re.findall(r"\b[A-Za-z][A-Za-z0-9\-]{3,}\b", sentence)
            if w.lower() not in stopwords
        ]
        # Deduplicate candidates preserving order, then shuffle so different words are tested each run
        unique_cands = list(dict.fromkeys(candidates))
        rng.shuffle(unique_cands)

        if want_tf:
            make_true = rng.choice([True, False])
            if make_true:
                statement = sentence.rstrip(".")
                prompt_prefix = rng.choice([
                    "Based on your PDF, evaluate this statement:",
                    "According to the uploaded notes, is this statement accurate?",
                    "Verify from your study material:",
                ])
                q_text = f"[{difficulty}] {prompt_prefix} \"{statement}.\""
                answer = "A"
                explanation = f"According to the uploaded document: \"{sentence}\""
            else:
                if unique_cands:
                    target = unique_cands[attempt_no % len(unique_cands)]
                    replacements = [v for v in vocab if v.lower() != target.lower()]
                    replacement = rng.choice(replacements) if replacements else "unrelated"
                    statement = re.sub(rf"\b{re.escape(target)}\b", replacement, sentence, count=1).rstrip(".")
                else:
                    statement = f"The document states the opposite of: {sentence.rstrip('.')}"
                prompt_prefix = rng.choice([
                    "Based on the uploaded document, evaluate this statement:",
                    "True or False according to your PDF:",
                    "Check this claim against your uploaded PDF:",
                ])
                q_text = f"[{difficulty}] {prompt_prefix} \"{statement}.\""
                answer = "B"
                explanation = f"This statement is false. The document actually states: \"{sentence}\""

            return {
                "question": q_text,
                "question_type": "True/False",
                "options": {"A": "True", "B": "False"},
                "answer": answer,
                "explanation": explanation,
                "figure_svg": fig_svg,
                "figure_path": fig_path,
                "figure_caption": fig_caption,
            }

        style = mcq_styles[(slot_idx + attempt_no) % len(mcq_styles)]
        correct_word = unique_cands[attempt_no % len(unique_cands)] if unique_cands else rng.choice(vocab)

        if style == "true_statement" and unique_cands:
            accurate_opt = sentence
            false_opts = []
            for cand in (unique_cands[:3] + [correct_word] * 3)[:3]:
                repls = [v for v in vocab if v.lower() != cand.lower()]
                mutated = re.sub(
                    rf"\b{re.escape(cand)}\b",
                    rng.choice(repls) if repls else "alternative",
                    sentence,
                    count=1,
                )
                if mutated != accurate_opt and mutated not in false_opts:
                    false_opts.append(mutated)
            while len(false_opts) < 3:
                false_opts.append(f"None of the concepts in '{correct_word}' apply to this topic ({len(false_opts) + 1}).")

            option_values = [accurate_opt] + false_opts[:3]
            rng.shuffle(option_values)
            letters = ["A", "B", "C", "D"]
            options = dict(zip(letters, option_values))
            answer = letters[option_values.index(accurate_opt)]
            q_text = f"[{difficulty}] Which statement accurately reflects your uploaded PDF regarding '{correct_word}'?"
            return {
                "question": q_text,
                "question_type": "MCQ",
                "options": options,
                "answer": answer,
                "explanation": f"Your document states: \"{sentence}\"",
                "figure_svg": fig_svg,
                "figure_path": fig_path,
                "figure_caption": fig_caption,
            }

        blanked = re.sub(rf"\b{re.escape(correct_word)}\b", "______", sentence, count=1)
        if "______" not in blanked:
            blanked = f"Which key term completes this concept from the document: {sentence}"

        distractors = [v for v in vocab if v.lower() != correct_word.lower()]
        rng.shuffle(distractors)
        chosen_distractors = (distractors + ["Architecture", "Optimization", "Abstraction"])[:3]

        option_values = [correct_word] + chosen_distractors
        rng.shuffle(option_values)
        letters = ["A", "B", "C", "D"]
        options = dict(zip(letters, option_values))
        answer = letters[option_values.index(correct_word)]

        if style == "term_match":
            q_text = f"[{difficulty}] Identify the missing term in this passage from your PDF: \"{blanked}\""
        else:
            q_text = f"[{difficulty}] Complete this concept from your uploaded PDF: \"{blanked}\""

        return {
            "question": q_text,
            "question_type": "MCQ",
            "options": options,
            "answer": answer,
            "explanation": f"The original document passage reads: \"{sentence}\"",
            "figure_svg": fig_svg,
            "figure_path": fig_path,
            "figure_caption": fig_caption,
        }

    for idx in range(num_questions):
        chosen = None
        max_tries = max(12, len(shuffled_sentences) * 4)
        for attempt in range(max_tries):
            sentence = shuffled_sentences[(idx + attempt) % len(shuffled_sentences)]
            candidate = _build_candidate(idx, sentence, attempt)
            norm = _normalize_for_dedupe(candidate["question"])
            if norm not in exclude_set and norm not in used_in_batch:
                chosen = candidate
                used_in_batch.add(norm)
                break

        if chosen is None:
            # All sentence/word permutations were previously asked; create a fresh randomized phrasing
            sentence = shuffled_sentences[idx % len(shuffled_sentences)]
            chosen = _build_candidate(idx, sentence, rng.randint(10, 99))
            variant_tag = rng.randint(100, 999)
            chosen["question"] = f"{chosen['question']} [Review #{variant_tag}]"
            used_in_batch.add(_normalize_for_dedupe(chosen["question"]))

        generated.append(chosen)

    return generated


def _generate_from_topic_locally(topic: str, difficulty: str, num_questions: int, question_type: str) -> list:
    """Offline educational fallback generator with contextual figures when AI_API_KEY is not configured."""
    lowered = topic.lower()
    bank = []
    if any(k in lowered for k in ("database", "dbms", "sql", "relational")):
        bank.extend(_BUILTIN_TOPIC_BANK["database"])
    if any(k in lowered for k in ("python", "data structure", "algorithm", "tree", "bst")):
        bank.extend(_BUILTIN_TOPIC_BANK["python"])
    if any(k in lowered for k in ("web", "http", "html", "css", "api", "network")):
        bank.extend(_BUILTIN_TOPIC_BANK["web"])
    if any(k in lowered for k in ("math", "geometry", "triangle", "calculus", "probab", "stat", "physics")):
        bank.extend(_BUILTIN_TOPIC_BANK["math"])

    if question_type in {"MCQ", "True/False"}:
        filtered = [q for q in bank if q["question_type"] == question_type]
    else:
        filtered = list(bank)

    dynamic_templates = [
        {
            "question": f"According to the workflow diagram below for {topic} ({difficulty} level), which stage immediately follows Analysis?",
            "question_type": "MCQ",
            "options": {
                "A": "Validation",
                "B": "Inputs",
                "C": "Skipping verification",
                "D": "Unchecked deployment",
            },
            "answer": "A",
            "explanation": f"As shown in the pipeline diagram, Stage 3 (Validation) follows Stage 2 (Analysis) before producing final output in {topic}.",
            "figure_svg": _SVG_PROCESS_PIPELINE,
            "figure_caption": f"Figure: Structured {topic[:40]} Workflow",
        },
        {
            "question": f"When studying {topic}, breaking complex problems into smaller, testable components reduces errors.",
            "question_type": "True/False",
            "options": {"A": "True", "B": "False"},
            "answer": "A",
            "explanation": f"Decomposition is a proven strategy across {topic} that isolates complexity and simplifies troubleshooting.",
        },
        {
            "question": f"Which approach is most effective when analyzing a {difficulty.lower()}-difficulty problem in {topic}?",
            "question_type": "MCQ",
            "options": {
                "A": "Guessing an implementation before defining requirements",
                "B": "Identifying constraints, inputs, and expected outputs first",
                "C": "Avoiding measurable performance or accuracy checks",
                "D": "Relying solely on unverified assumptions",
            },
            "answer": "B",
            "explanation": f"Defining constraints, inputs, and expected outcomes provides a rigorous foundation for solving {topic} problems.",
        },
        {
            "question": f"In {topic}, evaluating trade-offs between accuracy, efficiency, and complexity is unnecessary for {difficulty.lower()} tasks.",
            "question_type": "True/False",
            "options": {"A": "True", "B": "False"},
            "answer": "B",
            "explanation": f"Understanding trade-offs is essential in {topic} regardless of difficulty level.",
        },
        {
            "question": f"Look at the accuracy chart below. By how many percentage points did score improve from Week 1 to Week 3 while practicing {topic}?",
            "question_type": "MCQ",
            "options": {
                "A": "15 percentage points",
                "B": "30 percentage points",
                "C": "45 percentage points",
                "D": "20 percentage points",
            },
            "answer": "B",
            "explanation": "Week 1 is 60% and Week 3 is 90%, representing a 30 percentage point gain.",
            "figure_svg": _SVG_BAR_CHART,
            "figure_caption": f"Figure: Practice Accuracy Trend ({topic[:40]})",
        },
        {
            "question": f"Consistent self-testing with immediate feedback improves long-term retention in {topic}.",
            "question_type": "True/False",
            "options": {"A": "True", "B": "False"},
            "answer": "A",
            "explanation": "Active recall paired with immediate explanatory feedback is one of the strongest evidence-based learning techniques.",
        },
    ]

    results = list(filtered)
    template_idx = 0
    while len(results) < num_questions:
        candidate = dynamic_templates[template_idx % len(dynamic_templates)]
        template_idx += 1
        if question_type in {"MCQ", "True/False"} and candidate["question_type"] != question_type:
            if question_type == "True/False":
                idx_num = len(results) + 1
                item = {
                    "question": f"[{difficulty}] Based on the workflow diagram below, Validation occurs before Output in {topic}.",
                    "question_type": "True/False",
                    "options": {"A": "True", "B": "False"},
                    "answer": "A",
                    "explanation": f"In the diagram, Stage 3 (Validation) precedes Stage 4 (Output) for reliable results in {topic}.",
                }
                if idx_num == 1:
                    item["figure_svg"] = _SVG_PROCESS_PIPELINE
                    item["figure_caption"] = f"Figure: {topic[:40]} Process Flow"
                else:
                    item["question"] = f"[{difficulty}] Understanding core terminology and cause-and-effect relationships is essential in {topic} (Concept #{idx_num})."
                    item["explanation"] = f"Foundational terminology and causal reasoning are critical for mastering {topic}."
                results.append(item)
            else:
                results.append({
                    "question": f"[{difficulty}] Which strategy best supports effective problem-solving in {topic} (Item #{len(results) + 1})?",
                    "question_type": "MCQ",
                    "options": {
                        "A": f"Applying systematic analysis grounded in {topic} fundamentals",
                        "B": "Skipping verification of intermediate results",
                        "C": "Applying unrelated heuristics without testing",
                        "D": "Ignoring domain constraints",
                    },
                    "answer": "A",
                    "explanation": f"Systematic analysis grounded in {topic} fundamentals consistently yields accurate results.",
                })
        else:
            item = dict(candidate)
            if template_idx > len(dynamic_templates):
                item["question"] = f"{item['question']} (Set {len(results) + 1})"
            results.append(item)

    return results[:num_questions]


def generate_quiz(
    topic: str,
    difficulty: str = "Medium",
    num_questions: int = 5,
    question_type: str = "MCQ",
    source_text: str = None,
    pdf_figures: list = None,
    exclude_questions: list = None,
) -> dict:
    """
    Generate structured quiz questions (with optional figures) from a topic or extracted PDF text.
    Returns {"questions": [...], "mode": "live" | "demo", "notice": str | None}.
    """
    difficulty = difficulty if difficulty in VALID_DIFFICULTIES else "Medium"
    question_type = question_type if question_type in VALID_QUESTION_TYPES else "MCQ"
    num_questions = max(1, min(int(num_questions), 20))

    if is_live_ai_configured():
        prompt = _build_prompt(
            topic,
            difficulty,
            num_questions,
            question_type,
            source_text,
            pdf_figures=pdf_figures,
            exclude_questions=exclude_questions,
        )
        provider = os.getenv("AI_PROVIDER", "openai").strip().lower()
        api_url = os.getenv("AI_API_URL", "").lower()

        if provider == "gemini" or "generativelanguage.googleapis.com" in api_url:
            raw_output = _call_gemini(prompt)
        else:
            raw_output = _call_openai_compatible(prompt)

        raw_items = _extract_json_array(raw_output)
        normalized = [_normalize_question(item) for item in raw_items[:num_questions]]
        if not normalized:
            raise ValueError("The AI model returned 0 valid questions.")
        return {"questions": normalized, "mode": "live", "notice": None}

    if source_text:
        questions = _generate_from_pdf_locally(
            source_text,
            difficulty,
            num_questions,
            question_type,
            pdf_figures=pdf_figures,
            exclude_questions=exclude_questions,
        )
    else:
        questions = _generate_from_topic_locally(topic, difficulty, num_questions, question_type)

    normalized = [_normalize_question(q) for q in questions]
    return {
        "questions": normalized,
        "mode": "demo",
        "notice": "Generated using built-in Demo AI mode. Add AI_API_KEY in .env to enable live LLM generation.",
    }
