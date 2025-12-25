import os
import json
import re

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROGRESS_FILE = os.path.join(ROOT_DIR, ".progress.json")
KNOWLEDGE_FILE = os.path.join(ROOT_DIR, "knowledge.json")
LABS_DIR = os.path.join(ROOT_DIR, "labs")

def load_lab_metadata(lab_id):
    json_path = os.path.join(LABS_DIR, lab_id, "lab.json")
    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f)

    # Fallback to README parsing
    readme_path = os.path.join(LABS_DIR, lab_id, "README.md")
    if not os.path.exists(readme_path):
        return {"id": lab_id, "title": lab_id, "goal": "No description available."}

    with open(readme_path, "r", encoding="utf-8") as f:
        content = f.read()

    title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
    title = title_match.group(1).strip() if title_match else lab_id

    goal_match = re.search(r"###\s+目标\n(.*?)(?=\n###|$)", content, re.DOTALL)
    goal = goal_match.group(1).strip() if goal_match else "No goal specified."

    return {"id": lab_id, "title": title, "goal": goal}

def load_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r") as f:
            try:
                return json.load(f)
            except:
                return {"completed_labs": []}
    return {"completed_labs": []}

def load_knowledge():
    if os.path.exists(KNOWLEDGE_FILE):
        with open(KNOWLEDGE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"areas": []}

def get_topics_for_area_query(query):
    query = query.lower()
    knowledge = load_knowledge()
    matched_topics = set()
    matched_areas = []

    for area in knowledge.get("areas", []):
        if query in area["title"].lower() or query in area["id"].lower():
            matched_topics.update(area.get("topics", []))
            matched_areas.append(area["title"])

    return list(matched_topics), matched_areas

def check_prerequisites(lab_id):
    meta = load_lab_metadata(lab_id)
    prereqs = meta.get("prerequisites", [])
    if not prereqs: return []

    completed = load_progress().get("completed_labs", [])
    missing = [p for p in prereqs if p not in completed]
    return missing

def get_lab_context(lab_id):
    """Return (Area Title, Topic) for a given lab based on its tags."""
    meta = load_lab_metadata(lab_id)
    lab_tags = set(meta.get("tags", []))
    knowledge = load_knowledge()

    for area in knowledge.get("areas", []):
        for topic in area.get("topics", []):
            if topic in lab_tags:
                return area["title"], topic
    return None, None

def get_next_recommended_lab():
    """Find the best next lab to challenge."""
    all_labs = get_all_labs()
    progress = load_progress()
    completed = progress.get("completed_labs", [])

    uncompleted = [l for l in all_labs if l not in completed]
    if not uncompleted: return None

    unlocked = []
    for lab in uncompleted:
        meta = load_lab_metadata(lab)
        if meta.get("status") == "published" and not check_prerequisites(lab):
            unlocked.append(lab)

    if not unlocked: return None

    # Sort by importance (desc) then by ID
    lab_metas = []
    for lab in unlocked:
        meta = load_lab_metadata(lab)
        lab_metas.append({
            "id": lab,
            "importance": meta.get("importance", 1.0)
        })

    lab_metas.sort(key=lambda x: (-x['importance'], x['id']))
    return lab_metas[0]['id']

def save_progress(lab_id):
    progress = load_progress()
    if lab_id not in progress.get("completed_labs", []):
        if "completed_labs" not in progress:
            progress["completed_labs"] = []
        progress["completed_labs"].append(lab_id)
        with open(PROGRESS_FILE, "w") as f:
            json.dump(progress, f, indent=2)

def calculate_stats():
    progress = load_progress()
    completed = progress.get("completed_labs", [])
    all_labs = get_all_labs()
    knowledge = load_knowledge()

    total_xp = 0
    max_possible_xp = 0

    # Area Mastery: Area Title -> {title, passed_labs, total_labs, earned_xp, total_xp}
    area_mastery = {}
    for area in knowledge["areas"]:
        area_mastery[area["title"]] = {
            "title": area["title"],
            "passed_labs": 0,
            "total_labs": 0,
            "earned_xp": 0,
            "total_xp": 0,
        }

    # Map labs to areas based on curriculum metadata
    curriculum = load_curriculum()
    for meta in curriculum:
        lab_id = meta["id"]
        xp = meta.get("xp", 100)
        area_title = meta.get("area", "Uncategorized")

        if area_title not in area_mastery:
            area_mastery[area_title] = {
                "title": area_title,
                "passed_labs": 0,
                "total_labs": 0,
                "earned_xp": 0,
                "total_xp": 0,
            }

        area_mastery[area_title]["total_labs"] += 1
        area_mastery[area_title]["total_xp"] += xp
        max_possible_xp += xp

        if lab_id in completed:
            area_mastery[area_title]["passed_labs"] += 1
            area_mastery[area_title]["earned_xp"] += xp
            total_xp += xp

    import math
    level = math.floor(math.sqrt(total_xp / 100)) + 1

    return {
        "level": level,
        "total_xp": total_xp,
        "max_xp": max_possible_xp,
        "completed_count": len(completed),
        "total_count": len(curriculum),
        "area_mastery": area_mastery
    }

def get_player_title(level):
    if level < 2: return "C++ 初探者 (Novice)"
    if level < 3: return "变量学徒 (Variable Apprentice)"
    if level < 4: return "逻辑守卫 (Logic Guardian)"
    if level < 5: return "内存行者 (Memory Walker)"
    return "不沉的费曼 (Unsinkable Feynman)"

CURRICULUM_FILE = os.path.join(ROOT_DIR, "curriculum.json")

def load_curriculum():
    """Load the full curriculum list from JSON."""
    if os.path.exists(CURRICULUM_FILE):
        with open(CURRICULUM_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("curriculum", [])
    return []

def get_all_labs():
    """Return list of lab IDs physically present on disk."""
    if not os.path.exists(LABS_DIR):
        return []
    return [d for d in os.listdir(LABS_DIR) if os.path.isdir(os.path.join(LABS_DIR, d))]

def get_course_title():
    """Return the formal course title from curriculum.json."""
    if os.path.exists(CURRICULUM_FILE):
        with open(CURRICULUM_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("course_title", "Untitled Course")
    return "Untitled Course"

def get_course_description():
    """Return the formal course description from curriculum.json."""
    if os.path.exists(CURRICULUM_FILE):
        with open(CURRICULUM_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("course_description", "")
    return ""
