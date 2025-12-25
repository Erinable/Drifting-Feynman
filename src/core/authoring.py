import os
import json
import shutil
import re
import subprocess
from .ui import UI, Colors
from .metadata import (LABS_DIR, KNOWLEDGE_FILE, get_all_labs,
                       load_lab_metadata, load_knowledge, get_course_title,
                       get_course_description)

def load_curriculum():
    roadmap_path = "curriculum.json"
    if os.path.exists(roadmap_path):
        with open(roadmap_path, "r", encoding="utf-8") as f:
            return json.load(f).get("curriculum", [])
    return []

def cmd_create(lab_id, builder="simple"):
    lab_path = os.path.join(LABS_DIR, lab_id)

    if os.path.exists(lab_path):
        UI.print_fail(f"Lab '{lab_id}' already exists.")
        return

    # Try to find lab in roadmap
    curriculum = load_curriculum()
    entry = next((e for e in curriculum if e["id"] == lab_id), None)

    # Base Metadata
    if not entry:
        UI.print_warning(f"Lab '{lab_id}' not found in curriculum roadmap.")
        UI.print_info(f"Using default template. (Recommendation: Add to curriculum.json first)")
        meta = {
            "id": lab_id,
            "title": f"Lab: {lab_id}",
            "difficulty": 1,
            "tags": ["new"],
            "goal": "[在此描述实验目标]",
            "importance": 1.0,
            "xp": 100,
            "status": "drafting"
        }
    else:
        UI.print_success(f"Found '{lab_id}' in roadmap! Harvesting metadata...")
        meta = {
            "id": entry["id"],
            "title": entry["title"],
            "difficulty": entry.get("difficulty", 1),
            "tags": entry.get("tags", ["new"]),
            "goal": entry.get("goal", "[在此描述实验目标]"),
            "importance": entry.get("importance", 1.0),
            "xp": entry.get("xp", 100),
            "prerequisites": entry.get("prerequisites", []),
            "config": entry.get("config", {}),
            "dependencies": entry.get("dependencies", []),
            "area": entry.get("area", "Uncategorized"),
            "status": "drafting"
        }

    # Builder Configuration
    # Standardizing on CMake & GTest, but allow overrides from roadmap config
    entry_config = entry.get("config", {}) if entry else {}

    build_type = entry_config.get("build", "cmake")
    test_type = entry_config.get("test", "gtest")

    # Auto-detect benchmark from tags if not specified
    if "benchmark" in meta["tags"] and "test" not in entry_config:
        test_type = "benchmark"

    meta["build_config"] = {
        "type": build_type,
        "target": entry_config.get("target", "run_tests" if test_type == "gtest" else "run_benchmark"),
        "cmake_args": entry_config.get("cmake_args", ["-DCMAKE_BUILD_TYPE=Debug"])
    }

    meta["test_config"] = {
        "type": test_type
    }

    # Pass optional flags like asan/tsan
    if entry_config.get("asan"): meta["asan"] = True
    if entry_config.get("tsan"): meta["tsan"] = True

    # Benchmark specifics
    if test_type == "benchmark":
        meta["test_config"]["iterations"] = entry_config.get("iterations", 10)
        meta["test_config"]["max_time_ms"] = entry_config.get("max_time_ms", 100)

    os.makedirs(lab_path)
    os.makedirs(os.path.join(lab_path, "include"), exist_ok=True)
    os.makedirs(os.path.join(lab_path, "src"), exist_ok=True)
    os.makedirs(os.path.join(lab_path, "tests"), exist_ok=True)

    with open(os.path.join(lab_path, "lab.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    readme = f"# {meta['title']}\n\n### 目标\n{meta['goal']}\n\n### 任务\n[在此描述具体任务步骤]\n"
    with open(os.path.join(lab_path, "README.md"), "w", encoding="utf-8") as f:
        f.write(readme)

    # tests.json is no longer required for GTest projects, but we can skip it.
    # We only keep Metadata and README.

    # Solution & Reference Solution (Scaffold vs Answer)
    cuda_enabled = entry_config.get("cuda") or "cuda" in meta["tags"]
    src_ext = "cu" if cuda_enabled else "cpp"

    solution = f"""#include "solution.h"

// TODO: Implement your logic here
int add(int a, int b) {{
    return 0;
}}
"""
    ref_solution = f"""#include "solution.h"

int add(int a, int b) {{
    return a + b;
}}
"""
    header = """#ifndef SOLUTION_H
#define SOLUTION_H

int add(int a, int b);

#endif
"""
    test_main = """#include <gtest/gtest.h>
#include "solution.h"

TEST(SolutionTest, BasicAdd) {
    EXPECT_EQ(add(1, 2), 3);
}
"""

    trace_header = """#ifndef DF_TRACE_H
#define DF_TRACE_H

#include <iostream>
#include <fstream>
#include <string>
#include <chrono>
#include <mutex>

/**
 * Drifting Feynman - Lightweight Chrome Tracing Helper
 * Usage:
 *   DF_TRACE_EVENT("MyTask", "B"); // Begin
 *   DF_TRACE_EVENT("MyTask", "E"); // End
 */

inline void df_trace_event(const std::string& name, const std::string& ph) {
    static std::mutex mtx;
    const char* env_trace = std::getenv("DF_TRACE_FILE");
    if (!env_trace) return;

    static bool initialized = false;
    std::lock_guard<std::mutex> lock(mtx);

    std::ofstream out;
    if (!initialized) {
        out.open(env_trace, std::ios::out);
        out << "[\\n";
        initialized = true;
    } else {
        out.open(env_trace, std::ios::app);
        out << ",\\n";
    }

    auto now = std::chrono::steady_clock::now().time_since_epoch();
    auto ts = std::chrono::duration_cast<std::chrono::microseconds>(now).count();

    out << "  {\\"name\\": \\"" << name << "\\", \\"ph\\": \\"" << ph << "\\", \\"ts\\": " << ts << ", \\"pid\\": 1, \\"tid\\": 1}";
}

#define DF_TRACE_EVENT(name, ph) df_trace_event(name, ph)

#endif
"""

    # CMakeLists.txt with VERIFY_MODE switch and PLT support
    simd_config = entry_config.get("simd")
    simd_flags = ""
    if simd_config == "avx2":
        simd_flags = "set(CMAKE_CXX_FLAGS \"${CMAKE_CXX_FLAGS} -mavx2\")"
    elif simd_config == "neon":
        simd_flags = "set(CMAKE_CXX_FLAGS \"${CMAKE_CXX_FLAGS} -mfpu=neon\")"
    elif simd_config == "avx512":
        simd_flags = "set(CMAKE_CXX_FLAGS \"${CMAKE_CXX_FLAGS} -mavx512f\")"

    cuda_logic = ""
    if cuda_enabled:
        cuda_logic = "enable_language(CUDA)\nset(CMAKE_CUDA_STANDARD 14)"

    cmake_content = f"""cmake_minimum_required(VERSION 3.14)
project({lab_id})

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

{cuda_logic}
{simd_flags}

include(FetchContent)
FetchContent_Declare(
  googletest
  GIT_REPOSITORY https://github.com/google/googletest.git
  GIT_TAG v1.14.0
)
FetchContent_MakeAvailable(googletest)

# PLT Tools Support (Optional)
include(FindFLEX OPTIONAL)
include(FindBISON OPTIONAL)

# Choose between student solution and reference answer
if(VERIFY_MODE)
    set(SRC_FILE "src/reference_solution.{src_ext}")
    message(STATUS "Build Mode: [REFERENCE]")
else()
    set(SRC_FILE "src/solution.{src_ext}")
    message(STATUS "Build Mode: [STUDENT]")
endif()

# Dynamic PLT Source Generation
set(PLT_SRCS "")
if(FLEX_FOUND AND BISON_FOUND)
    # Example for scanner.l and parser.y
    # FLEX_TARGET(MyScanner src/scanner.l ${{CMAKE_CURRENT_BINARY_DIR}}/scanner.cpp)
    # BISON_TARGET(MyParser src/parser.y ${{CMAKE_CURRENT_BINARY_DIR}}/parser.cpp)
    # add_flex_bison_dependency(MyScanner MyParser)
    # list(APPEND PLT_SRCS ${{FLEX_MyScanner_OUTPUTS}} ${{BISON_MyParser_OUTPUTS}})
endif()

add_library(solution_lib ${{SRC_FILE}} ${{PLT_SRCS}})
target_include_directories(solution_lib PUBLIC include)

add_executable(run_tests tests/test_main.cpp)
target_link_libraries(run_tests solution_lib GTest::gtest_main)
"""

    # Write files
    with open(os.path.join(lab_path, "include", "solution.h"), "w") as f: f.write(header)

    if entry_config.get("trace"):
        os.makedirs(os.path.join(lab_path, "include", "drifting_feynman"), exist_ok=True)
        with open(os.path.join(lab_path, "include", "drifting_feynman", "trace.h"), "w") as f:
            f.write(trace_header)

    with open(os.path.join(lab_path, "src", f"solution.{src_ext}"), "w") as f: f.write(solution)
    with open(os.path.join(lab_path, "src", f"reference_solution.{src_ext}"), "w") as f: f.write(ref_solution)
    with open(os.path.join(lab_path, "tests", "test_main.cpp"), "w") as f: f.write(test_main)
    with open(os.path.join(lab_path, "CMakeLists.txt"), "w") as f: f.write(cmake_content)

    # vcpkg.json generation if dependencies exist
    deps = meta.get("dependencies", [])
    if deps:
        vcpkg_data = {
            "name": lab_id.replace("_", "-"),
            "version-string": "0.1.0",
            "dependencies": deps
        }
        with open(os.path.join(lab_path, "vcpkg.json"), "w", encoding="utf-8") as f:
            json.dump(vcpkg_data, f, indent=2, ensure_ascii=False)
        UI.print_info(f"Generated vcpkg.json with {len(deps)} dependencies.")

    UI.print_success(f"Created new lab: {lab_id} (Standard: CMake/GTest)")
    UI.print_info(f"Structure: include/, src/, tests/, CMakeLists.txt")

def cmd_sync(purge=False):
    UI.print_header("Curriculum Synchronization (Super Sync)")

    # --- Phase 1: Top-Down (Roadmap -> Labs) ---
    UI.print_info("Phase 1: Propagating Roadmap metadata to Labs...")
    roadmap_path = "curriculum.json"
    if os.path.exists(roadmap_path):
        with open(roadmap_path, "r", encoding="utf-8") as f:
            curriculum = json.load(f).get("curriculum", [])

        labs = get_all_labs()
        updated_labs = 0

        for entry in curriculum:
            lab_id = entry["id"]
            if lab_id in labs:
                lab_json_path = os.path.join(LABS_DIR, lab_id, "lab.json")
                with open(lab_json_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)

                changed = False
                # Sync pedagogical and descriptive fields
                for key in ["title", "goal", "tags", "importance", "xp", "difficulty", "prerequisites", "config"]:
                    if key in entry and meta.get(key) != entry[key]:
                        meta[key] = entry[key]
                        changed = True

                # Special: Apply specific configs from the 'config' blob to the flat structure
                if "config" in entry:
                    cfg = entry["config"]
                    if "asan" in cfg:
                        if meta.get("asan") != cfg["asan"]:
                            meta["asan"] = cfg["asan"]
                            changed = True
                    if "tsan" in cfg:
                        if meta.get("tsan") != cfg["tsan"]:
                            meta["tsan"] = cfg["tsan"]
                            changed = True
                    if "test" in cfg:
                        if meta.get("test_config", {}).get("type") != cfg["test"]:
                            meta.setdefault("test_config", {})["type"] = cfg["test"]
                            changed = True

                    # Benchmark specifics sync
                    if meta.get("test_config", {}).get("type") == "benchmark":
                        for bench_key in ["iterations", "max_time_ms"]:
                            if bench_key in cfg:
                                if meta["test_config"].get(bench_key) != cfg[bench_key]:
                                    meta["test_config"][bench_key] = cfg[bench_key]
                                    changed = True

                if changed:
                    with open(lab_json_path, "w", encoding="utf-8") as f:
                        json.dump(meta, f, indent=2, ensure_ascii=False)
                    print(f"  {Colors.GREEN}✔{Colors.ENDC} Synced meta for {lab_id}")
                    updated_labs += 1
        UI.print_success(f"Top-down sync complete. {updated_labs} labs updated.")
    else:
        UI.print_warning("curriculum.json not found. Skipping Phase 1.")

    # --- Phase 2: Bottom-Up (Labs -> Knowledge Map) ---
    UI.print_info("Phase 2: Harvesting tags into Knowledge Map...")
    labs = get_all_labs()
    knowledge = load_knowledge()
    all_lab_tags = set()
    for lab in labs:
        meta = load_lab_metadata(lab)
        all_lab_tags.update(meta.get("tags", []))

    categorized_topics = set()
    for area in knowledge.get("areas", []):
        categorized_topics.update(area.get("topics", []))

    missing_tags = all_lab_tags - categorized_topics
    if missing_tags:
        uncategorized_area = next((a for a in knowledge["areas"] if a["id"] == "uncategorized"), None)
        if not uncategorized_area:
            uncategorized_area = {"id": "uncategorized", "title": "待分类 (Uncategorized)", "topics": []}
            knowledge["areas"].append(uncategorized_area)

        for tag in sorted(list(missing_tags)):
            if tag not in uncategorized_area["topics"]:
                uncategorized_area["topics"].append(tag)
                print(f"  + Added topic: {Colors.CYAN}{tag}{Colors.ENDC}")
        UI.print_success(f"Knowledge map updated with {len(missing_tags)} new topics.")
    else:
        UI.print_info("No new topics found. Knowledge map is up to date.")

    if purge:
        removed_count = 0
        for area in knowledge.get("areas", []):
            original_topics = area.get("topics", [])
            active_topics = [t for t in original_topics if t in all_lab_tags]
            removed = set(original_topics) - set(active_topics)
            if removed:
                area["topics"] = active_topics
                removed_count += len(removed)
                for r in removed:
                    print(f"  - Purged orphan topic: {Colors.RED}{r}{Colors.ENDC}")
        if removed_count > 0:
            UI.print_success(f"Purged {removed_count} orphaned topics.")

    with open(KNOWLEDGE_FILE, "w", encoding="utf-8") as f:
        json.dump(knowledge, f, indent=2, ensure_ascii=False)

    UI.print_success("Super Sync complete. Curriculum is consistent.")

def parse_syllabus_markdown(source_path):
    if not os.path.exists(source_path):
        return None

    with open(source_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Regex patterns for parsing the hierarchy
    title_pattern = r"^#\s+(?P<title>.+)$"
    area_pattern = r"^## (?P<title>.+)$"
    lab_pattern = r"^- \[(?P<id>[^\]]+)\] (?P<title>.+)$"
    goal_pattern = r"^\s+- Goal:\s*(?P<val>.+)$"
    tags_pattern = r"^\s+- Tags:\s*(?P<val>.+)$"
    metrics_pattern = r"^\s+- XP:\s*(?P<xp>\d+),\s*Difficulty:\s*(?P<diff>\d+)"
    xp_only_pattern = r"^\s+- XP:\s*(?P<xp>\d+)$"
    diff_only_pattern = r"^\s+- Difficulty:\s*(?P<diff>\d+)$"
    prereq_pattern = r"^\s+- Prereqs:\s*(?P<val>.+)$"
    config_pattern = r"^\s+- Config:\s*(?P<val>.+)$"
    deps_pattern = r"^\s+- Dependencies:\s*(?P<val>.+)$"

    parsed_curriculum = []
    course_title = "Untitled Course"
    course_description = ""
    current_area = "Uncategorized"
    current_lab = None

    in_intro = False

    for line in content.splitlines():
        # Capture Course Title (First H1)
        if course_title == "Untitled Course":
            title_match = re.match(title_pattern, line)
            if title_match:
                course_title = title_match.group("title").strip()
                in_intro = True
                continue

        area_match = re.match(area_pattern, line)
        if area_match:
            current_area = area_match.group("title").strip()
            in_intro = False
            continue

        # If we are in the intro section (after H1, before H2), gather text as description
        if in_intro and not line.strip().startswith("#"):
            if line.strip():
                course_description += line.strip() + " "
            continue

        header_match = re.match(lab_pattern, line)
        if header_match:
            if current_lab:
                parsed_curriculum.append(current_lab)
            current_lab = {
                "id": header_match.group("id"),
                "title": header_match.group("title"),
                "goal": "",
                "tags": [],
                "xp": 0,
                "difficulty": 0,
                "prerequisites": [],
                "config": {},
                "dependencies": [],
                "area": current_area
            }
            continue

        if not current_lab:
            continue

        goal_match = re.match(goal_pattern, line)
        if goal_match:
            current_lab["goal"] = goal_match.group("val").strip()
            continue

        tags_match = re.match(tags_pattern, line)
        if tags_match:
            current_lab["tags"] = [t.strip() for t in tags_match.group("val").split(",")]
            continue

        metrics_match = re.match(metrics_pattern, line)
        if metrics_match:
            current_lab["xp"] = int(metrics_match.group("xp"))
            current_lab["difficulty"] = int(metrics_match.group("diff"))
            continue

        xp_match = re.match(xp_only_pattern, line)
        if xp_match:
            current_lab["xp"] = int(xp_match.group("xp"))
            continue

        diff_match = re.match(diff_only_pattern, line)
        if diff_match:
            current_lab["difficulty"] = int(diff_match.group("diff"))
            continue

        prereq_match = re.match(prereq_pattern, line)
        if prereq_match:
            current_lab["prerequisites"] = [p.strip() for p in prereq_match.group("val").split(",")]
            continue

        config_match = re.match(config_pattern, line)
        if config_match:
            # Parse key=value pairs, e.g., "test=benchmark, asan=true"
            parts = [p.strip() for p in config_match.group("val").split(",")]
            for part in parts:
                if "=" in part:
                    k, v = part.split("=", 1)
                    # Convert to bool if appropriate
                    v_clean = v.strip()
                    if v_clean.lower() == "true":
                        v_clean = True
                    elif v_clean.lower() == "false":
                        v_clean = False
                    elif v_clean.isdigit():
                        v_clean = int(v_clean)
                    current_lab["config"][k.strip()] = v_clean
            continue

        deps_match = re.match(deps_pattern, line)
        if deps_match:
            current_lab["dependencies"] = [d.strip() for d in deps_match.group("val").split(",")]
            continue

    if current_lab:
        parsed_curriculum.append(current_lab)

    return {
        "title": course_title,
        "description": course_description.strip(),
        "labs": parsed_curriculum
    }

def cmd_ingest_syllabus(source_path="syllabus.md"):
    UI.print_header(f"Ingesting Syllabus: {source_path}")

    ingest_data = parse_syllabus_markdown(source_path)
    if ingest_data is None:
        UI.print_fail(f"Source file not found: {source_path}")
        return

    course_title = ingest_data["title"]
    course_description = ingest_data["description"]
    new_curriculum = ingest_data["labs"]

    # Strict Sync into curriculum.json (Syllabus is the Law)
    roadmap_path = "curriculum.json"
    existing_roadmap = {"curriculum": [], "course_title": "Untitled Course", "course_description": ""}
    if os.path.exists(roadmap_path):
        with open(roadmap_path, "r", encoding="utf-8") as f:
            existing_roadmap = json.load(f)

    existing_map = {item["id"]: item for item in existing_roadmap.get("curriculum", [])}
    new_ids = {item["id"] for item in new_curriculum}

    # Check for pruned labs
    pruned_count = 0
    for lab_id in list(existing_map.keys()):
        if lab_id not in new_ids:
            print(f"  {Colors.YELLOW}⚠{Colors.ENDC} Pruning orphaned lab from roadmap: {Colors.RED}{lab_id}{Colors.ENDC}")
            pruned_count += 1

    final_curriculum = []
    area_map = {}

    for item in new_curriculum:
        lab_id = item["id"]
        area_name = item.get("area", "Uncategorized")
        if area_name not in area_map:
            area_map[area_name] = set()
        area_map[area_name].update(item.get("tags", []))

        if lab_id in existing_map:
            # Update existing with current syllabus values
            existing_item = existing_map[lab_id]
            for key in ["title", "goal", "tags", "xp", "difficulty", "prerequisites", "area", "config", "dependencies"]:
                if key in item:
                    existing_item[key] = item[key]
            final_curriculum.append(existing_item)
        else:
            final_curriculum.append(item)
            print(f"  {Colors.GREEN}✔{Colors.ENDC} New lab detected: {lab_id}")

    existing_roadmap["curriculum"] = final_curriculum
    existing_roadmap["course_title"] = course_title
    existing_roadmap["course_description"] = course_description

    with open(roadmap_path, "w", encoding="utf-8") as f:
        json.dump(existing_roadmap, f, indent=2, ensure_ascii=False)

    UI.print_success(f"Ingestion complete. {len(final_curriculum)} labs in roadmap. {course_title}")

    # --- Sync into knowledge.json Areas ---
    knowledge = load_knowledge()
    knowledge["course_title"] = course_title
    knowledge["course_description"] = course_description
    new_areas = []

    import hashlib
    for area_title, area_tags in area_map.items():
        # Create a stable ID from the title
        area_id = hashlib.md5(area_title.encode()).hexdigest()[:8]
        if area_id.startswith("1") or area_id.startswith("0"): area_id = "a" + area_id
        if "Uncategorized" in area_title: area_id = "uncategorized"

        new_areas.append({
            "id": area_id,
            "title": area_title,
            "topics": sorted(list(area_tags))
        })

    knowledge["areas"] = new_areas
    with open(KNOWLEDGE_FILE, "w", encoding="utf-8") as f:
        json.dump(knowledge, f, indent=2, ensure_ascii=False)
    UI.print_success("Knowledge areas synchronized with syllabus hierarchy.")

    if pruned_count > 0:
        UI.print_warning(f"Syllabus ingested. {pruned_count} labs pruned from roadmap.")
    else:
        UI.print_success(f"Syllabus ingested into curriculum.json. Total labs: {len(final_curriculum)}")

def cmd_publish(lab_id):
    UI.print_header(f"Admission Gate: Publishing {lab_id}")

    # 1. Run Integrity Audit
    errors = cmd_lint(lab_id)
    if errors > 0:
        UI.print_fail(f"Publish blocked. Lab {lab_id} has {errors} unresolved issues.")
        print(f"  {Colors.YELLOW}Tip: Ensure your lab is synced with 'make sync' and linting passes.{Colors.ENDC}")
        return

    # 2. Verify Reference Solution
    UI.print_info("Verifying Reference Solution...")
    from .grader import check_single_lab
    result = check_single_lab(lab_id, quiet=True, verify_mode=True)

    if not result or result.get("passed", 0) != result.get("total", 0) or result.get("total", 0) == 0:
        UI.print_fail("Publishing REJECTED: Reference solution failed logic verification.")
        if result:
            print(f"  Passed: {result['passed']}/{result['total']}")
        return

    # 3. Mark as Published
    lab_json_path = os.path.join(LABS_DIR, lab_id, "lab.json")
    with open(lab_json_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    meta["status"] = "published"
    with open(lab_json_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    UI.print_success(f"CONGRATULATIONS! '{lab_id}' is now PUBLISHED and visible to students.")

def cmd_dist():
    import shutil
    UI.print_header("Master Course Distribution")

    # 1. Verification Gate - Only check PUBLISHED labs
    UI.print_info("Verifying published labs integrity before packaging...")

    labs = get_all_labs()
    errors = 0
    published_labs = []
    for lab_id in labs:
        meta = load_lab_metadata(lab_id)
        if meta.get("status") == "published":
            published_labs.append(lab_id)
            errors += cmd_lint(lab_id)

    if not published_labs:
        UI.print_fail("No published labs found. Run 'make publish lab=<id>' first.")
        return

    if errors > 0:
        UI.print_fail(f"Distribution blocked. Published labs have {errors} integrity issues.")
        print(f"  {Colors.YELLOW}Tip: Run 'make lint lab=<id>' to check specific labs.{Colors.ENDC}")
        return
    dist_dir = "dist"

    if os.path.exists(dist_dir):
        UI.print_info(f"Cleaning existing {dist_dir}...")
        shutil.rmtree(dist_dir)

    os.makedirs(dist_dir)
    os.makedirs(os.path.join(dist_dir, "labs"))

    # 1. Copy core system files (except curriculum.json and knowledge.json which need filtering)
    core_files = ["src", "df.py", "hello.cpp"] # Handled Makefile, README, curriculum.json, knowledge.json specially
    for f in core_files:
        if os.path.exists(f):
            if os.path.isdir(f):
                shutil.copytree(f, os.path.join(dist_dir, f))
            else:
                shutil.copy2(f, os.path.join(dist_dir, f))
            print(f"  {Colors.GREEN}✔{Colors.ENDC} Packaged: {f}")

    # 1.0.1: Generate filtered curriculum.json (only published labs)
    curriculum = load_curriculum()
    filtered_curriculum = []
    published_areas = set()

    for entry in curriculum:
        lab_id = entry.get("id")
        if lab_id in [lab for lab in published_labs]:
            filtered_curriculum.append(entry)
            # Track which areas have published labs
            if entry.get("area"):
                published_areas.add(entry.get("area"))

    dist_curriculum = {"curriculum": filtered_curriculum}
    with open(os.path.join(dist_dir, "curriculum.json"), "w", encoding="utf-8") as f:
        json.dump(dist_curriculum, f, indent=2, ensure_ascii=False)
    print(f"  {Colors.GREEN}✔{Colors.ENDC} Generated: curriculum.json ({len(filtered_curriculum)} labs)")

    # 1.0.2: Generate filtered knowledge.json (only areas with published labs)
    from .metadata import load_knowledge
    knowledge = load_knowledge()
    filtered_areas = [area for area in knowledge.get("areas", []) if area.get("title") in published_areas]

    dist_knowledge = {
        "areas": filtered_areas,
        "course_title": knowledge.get("course_title", ""),
        "course_description": knowledge.get("course_description", "")
    }
    with open(os.path.join(dist_dir, "knowledge.json"), "w", encoding="utf-8") as f:
        json.dump(dist_knowledge, f, indent=2, ensure_ascii=False)
    print(f"  {Colors.GREEN}✔{Colors.ENDC} Generated: knowledge.json ({len(filtered_areas)} areas)")

    # 1.1: Sanitize Makefile
    if os.path.exists("Makefile"):
        with open("Makefile", "r", encoding="utf-8") as f:
            lines = f.readlines()

        sanitized_lines = []
        skip_mode = False
        for line in lines:
            if "# Author commands" in line:
                skip_mode = True
                continue
            if "# Build hello.cpp" in line or "clean:" in line:
                skip_mode = False

            if not skip_mode:
                if line.startswith(".PHONY:"):
                    parts = line.split()
                    author_targets = {"create", "sync", "lint", "profile", "roadmap", "rebuild", "publish", "update-roadmap", "dist", "clean-dist"}
                    sanitized_phony = " ".join([p for p in parts if p not in author_targets])
                    sanitized_lines.append(sanitized_phony + "\n")
                else:
                    sanitized_lines.append(line)

        with open(os.path.join(dist_dir, "Makefile"), "w", encoding="utf-8") as f:
            f.writelines(sanitized_lines)
        print(f"  {Colors.GREEN}✔{Colors.ENDC} Packaged & Sanitized: Makefile")

    # 1.2: Generate Dynamic README.md for the course
    course_title = get_course_title()
    course_description = get_course_description()
    curriculum = load_curriculum()

    # Use a default if description is empty
    if not course_description:
        course_description = "欢迎来到本课程！这是一个由 **Drifting Feynman** 平台驱动的 C++ 游戏化学习环境。通过这一系列的闯关实验，你将深入理解 C++ 的核心逻辑与底层机制。"

    # Extract unique chapters (areas) in order
    chapters = []
    seen_areas = set()
    for item in curriculum:
        area = item.get("area", "Uncategorized")
        if area not in seen_areas:
            chapters.append(area)
            seen_areas.add(area)

    readme_content = [
        f"# {course_title}\n",
        f"{course_description}\n",
        "## 🚀 快速上手 (Student Guide)\n",
        "### 1. 查看进度",
        "```bash",
        "make list     # 查看完整的课程大纲 (Chapters/Labs)",
        "make help     # 显示你的当前进度与等级摘要",
        "make profile  # 查看你的个人成就卡片与技能地图",
        "```\n",
        "### 2. 开启挑战",
        "```bash",
        "make start lab=<ID> # 初始化实验环境并阅读目标指引",
        "```\n",
        "### 3. 验证并赚取经验",
        "在大纲指定的实验目录中编写代码后，运行：",
        "```bash",
        "make grade    # 运行自动化测试并结算经验值 (XP)",
        "```\n",
        "## 🗺️ 课程路线图\n"
    ]

    for i, chapter in enumerate(chapters, 1):
        readme_content.append(f"{i}. **{chapter}**")

    readme_content.extend([
        "\n---\n",
        "*Powered by Drifting Feynman - A Sovereign Curriculum Factory.*",
        "*愿你在 C++ 的海洋中，做那个不沉的费曼。*"
    ])

    with open(os.path.join(dist_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(readme_content))
    print(f"  {Colors.GREEN}✔{Colors.ENDC} Packaged & Generated: README.md")

    # 2. Copy labs with physical purging
    labs = get_all_labs()
    published_count = 0

    for lab_id in labs:
        meta = load_lab_metadata(lab_id)
        if meta.get("status") != "published":
            continue

        published_count += 1
        src_lab_path = os.path.join(LABS_DIR, lab_id)
        dst_lab_path = os.path.join(dist_dir, "labs", lab_id)
        os.makedirs(dst_lab_path)

        # Essential metadata
        essential_files = ["README.md", "lab.json", "vcpkg.json", "conanfile.txt"]
        for f in essential_files:
            src_f = os.path.join(src_lab_path, f)
            if os.path.exists(src_f):
                shutil.copy2(src_f, os.path.join(dst_lab_path, f))

        # CMake project files
        build_type = meta.get("build_config", {}).get("type", "simple")
        if build_type == "cmake":
            # Copy CMakeLists.txt
            cmake_file = os.path.join(src_lab_path, "CMakeLists.txt")
            if os.path.exists(cmake_file):
                shutil.copy2(cmake_file, os.path.join(dst_lab_path, "CMakeLists.txt"))

            # Copy include/ directory (header files)
            include_dir = os.path.join(src_lab_path, "include")
            if os.path.exists(include_dir):
                shutil.copytree(include_dir, os.path.join(dst_lab_path, "include"))

            # Copy tests/ directory (GTest files)
            tests_dir = os.path.join(src_lab_path, "tests")
            if os.path.exists(tests_dir):
                shutil.copytree(tests_dir, os.path.join(dst_lab_path, "tests"))

            # Copy sanitized src/ directory (scaffold only)
            src_dir = os.path.join(src_lab_path, "src")
            if os.path.exists(src_dir):
                dst_src_dir = os.path.join(dst_lab_path, "src")
                os.makedirs(dst_src_dir)
                for item in os.listdir(src_dir):
                    if not item.startswith("reference_"):
                        shutil.copy2(os.path.join(src_dir, item), os.path.join(dst_src_dir, item))
        else:
            # Legacy Simple Mode handling (if any)
            for f in ["solution.cpp", "tests.json"]:
                src_f = os.path.join(src_lab_path, f)
                if os.path.exists(src_f) and not f.startswith("reference_"):
                    shutil.copy2(src_f, os.path.join(dst_lab_path, f))

        print(f"  {Colors.GREEN}✔{Colors.ENDC} Sanitized: {lab_id}")

    UI.print_divider(60)
    UI.print_success(f"Distribution complete! {published_count} labs included in 'dist/'.")
    UI.print_info("The 'dist/' folder is now ready to be zipped and shared with students.")

# Removed redundant cmd_sync. Integrated into Super Sync above.

def cmd_rebuild():
    UI.print_header("Curriculum Rebuild")
    curriculum = load_curriculum()
    if not curriculum:
        UI.print_fail("No curriculum roadmap found in curriculum.json.")
        return

    existing_labs = get_all_labs()
    recreated = 0

    for entry in curriculum:
        lab_id = entry["id"]
        if lab_id not in existing_labs:
            print(f"Rebuilding missing lab: {Colors.YELLOW}{lab_id}{Colors.ENDC}...")
            cmd_create(lab_id)
            recreated += 1

    if recreated > 0:
        UI.print_success(f"Rebuild complete. Recreated {recreated} labs from roadmap.")
    else:
        UI.print_info("All labs in roadmap are already present. Nothing to rebuild.")

def cmd_lint(target):
    labs = get_all_labs() if target == "all" else [target]

    UI.print_title(f"Linting {len(labs)} lab(s)")
    errors = 0
    for lab in labs:
        lab_path = os.path.join(LABS_DIR, lab)
        print(f"Checking {lab}...", end=" ")

        issues = []
        # Core file existence
        required_files = ["README.md", "lab.json"]
        meta = {}
        if os.path.exists(os.path.join(lab_path, "lab.json")):
            try:
                with open(os.path.join(lab_path, "lab.json"), "r", encoding="utf-8") as f:
                    meta = json.load(f)
            except: pass

        build_type = meta.get("build_config", {}).get("type", "simple")
        if build_type != "cmake":
            required_files.append("tests.json")

        for f in required_files:
            if not os.path.exists(os.path.join(lab_path, f)):
                issues.append(f"Missing {f}")

        if os.path.exists(os.path.join(lab_path, "tests.json")):
            try:
                with open(os.path.join(lab_path, "tests.json"), "r", encoding="utf-8") as f:
                    json.load(f)
            except: issues.append("Invalid tests.json (syntax error)")

        if meta:
            if "new" in meta.get("tags", []):
                issues.append("Generic tag 'new' found (please categorize)")
            if meta.get("title") == f"Lab: {lab}":
                issues.append("Default title found (please rename)")

        # Quality check: Look for placeholders in README
        readme_path = os.path.join(lab_path, "README.md")
        if os.path.exists(readme_path):
            with open(readme_path, "r", encoding="utf-8") as f:
                content = f.read()
                if "[在此描述" in content:
                    issues.append("README contains default template placeholders")
                if "TODO" in content:
                    issues.append("README contains TODOs")

        # Reference Solution check (Crucial for multi-file standard)
        ref_found = False
        if build_type == "cmake":
            src_dir = os.path.join(lab_path, "src")
            if os.path.exists(src_dir):
                for item in os.listdir(src_dir):
                    if item.startswith("reference_") and item.endswith(".cpp"):
                        ref_found = True
                        # Quality check for logic markers
                        with open(os.path.join(src_dir, item), "r", encoding="utf-8") as f:
                            if "TODO" in f.read():
                                issues.append(f"{item} still contains 'TODO' (logic must be complete)")
            if not ref_found:
                issues.append("Missing reference_*.cpp in src/ (required for CMake projects)")
        else:
            # Legacy Simple Mode
            ref_path = os.path.join(lab_path, "reference_solution.cpp")
            if os.path.exists(ref_path):
                with open(ref_path, "r", encoding="utf-8") as f:
                    if "TODO" in f.read():
                        issues.append("reference_solution.cpp still contains 'TODO'")
            else:
                issues.append("Missing reference_solution.cpp (required for legacy projects)")

        if not issues:
            UI.print_success("OK")
        else:
            UI.print_fail("FAIL")
            for issue in issues:
                print(f"  - {issue}")
            errors += len(issues)

    # 3. Global consistency check (Knowledge Map) - Only for 'all'
    if target == "all":
        knowledge = load_knowledge()
        categorized_topics = set()
        for area in knowledge.get("areas", []):
            categorized_topics.update(area.get("topics", []))

        all_lab_tag_sets = []
        for lab in get_all_labs():
            meta = load_lab_metadata(lab)
            all_lab_tag_sets.append(set(meta.get("tags", [])))

        all_lab_tags = set().union(*all_lab_tag_sets) if all_lab_tag_sets else set()

        untracked = all_lab_tags - categorized_topics
        if untracked:
            UI.print_warning(f"Found {len(untracked)} untracked topics in knowledge map: {', '.join(untracked)}")
            print(f"  {Colors.YELLOW}Tip: Run 'make sync' to add them to knowledge.json{Colors.ENDC}")
            errors += 1
        # 4. Roadmap Alignment Check (Roadmap vs Disk)
        curriculum = load_curriculum()
        roadmap_ids = {e["id"] for e in curriculum}
        orphans = [l for l in get_all_labs() if l not in roadmap_ids]
        if orphans:
            UI.print_warning(f"Found {len(orphans)} labs not in curriculum roadmap: {', '.join(orphans)}")
            print(f"  {Colors.YELLOW}Recommendation: Add them to curriculum.json to formalize the syllabus.{Colors.ENDC}")
            errors += 1

        # 5. Roadmap Sovereignty Check (Syllabus vs. Roadmap JSON)
        if os.path.exists("syllabus.md"):
            print("Checking Syllabus sovereignty...", end=" ")
            draft_data = parse_syllabus_markdown("syllabus.md")
            draft = draft_data["labs"] if draft_data else []
            drift_issues = []
            curriculum = load_curriculum()
            blueprint_map = {item["id"]: item for item in curriculum}
            draft_ids = {item["id"] for item in draft}

            # 5a. Detect deletions/additions
            blueprint_ids = set(blueprint_map.keys())
            if draft_ids != blueprint_ids:
                drift_issues.append("Syllabus and Roadmap have different sets of Lab IDs")

            # 5b. Detect content drift
            for d_item in draft:
                lid = d_item["id"]
                if lid in blueprint_map:
                    b_item = blueprint_map[lid]
                    for key in ["title", "xp", "difficulty"]:
                        if str(d_item.get(key)) != str(b_item.get(key)):
                            drift_issues.append(f"Content drift for {lid}: '{key}' mismatch")

            if drift_issues:
                UI.print_fail("FAIL")
                for issue in drift_issues:
                    print(f"  - {issue}")
                print(f"  {Colors.YELLOW}Tip: Run 'make ingest' to restore syllabus sovereignty.{Colors.ENDC}")
                errors += len(drift_issues)
            else:
                UI.print_success("OK")

    print(f"\nFinal check complete. Total issues: {errors}")
    return errors

def cmd_roadmap():
    UI.print_header("Curriculum Roadmap Dashboard")
    curriculum = load_curriculum()
    existing_labs = get_all_labs()

    headers = ["ID", "Title", "Status"]
    rows = []

    for entry in curriculum:
        lab_id = entry["id"]
        if lab_id not in existing_labs:
            status = f"{Colors.RED}◈ Not Started{Colors.ENDC}"
        else:
            meta = load_lab_metadata(lab_id)
            cur_status = meta.get("status", "drafting")

            if cur_status == "published":
                status = f"{Colors.GREEN}✔ Published{Colors.ENDC}"
            else:
                status = f"{Colors.YELLOW}✎ Drafting{Colors.ENDC}"

        rows.append([lab_id, entry["title"], status])

    UI.print_table(headers, rows)
    print()
    print(f"Tips: Use '{Colors.YELLOW}make create lab=<id>{Colors.ENDC}' to start a planned lab.")

def cmd_reset():
    UI.print_header("Nuclear Reset: Project Re-initialization")
    print(f"{Colors.RED}{Colors.BOLD}WARNING: This will permanently delete:{Colors.ENDC}")
    print(f"  - All labs in 'labs/'")
    print(f"  - All distribution packages in 'dist/'")
    print(f"  - Curriculum metadata (curriculum.json)")
    print(f"  - Knowledge map (knowledge.json)")
    print(f"  - Student progress (.progress.json)")
    print(f"\n{Colors.YELLOW}Syllabus (syllabus.md) and source code will be PRESERVED.{Colors.ENDC}")

    confirm = input(f"\nAre you absolutely sure you want to proceed? [y/N]: ").strip().lower()
    if confirm != 'y':
        UI.print_info("Reset aborted. No files were harmed.")
        return

    UI.print_info("Executing Nuclear Reset...")

    # 1. Purge directories
    targets_dir = [LABS_DIR, "dist"]
    for d in targets_dir:
        if os.path.exists(d):
            shutil.rmtree(d)
            print(f"  {Colors.RED}✘{Colors.ENDC} Purged directory: {d}")

    # 2. Purge metadata files
    targets_file = ["curriculum.json", "knowledge.json", ".progress.json"]
    for f in targets_file:
        if os.path.exists(f):
            os.remove(f)
            print(f"  {Colors.RED}✘{Colors.ENDC} Purged file: {f}")

    # 3. Re-create empty labs directory
    os.makedirs(LABS_DIR)
    print(f"  {Colors.GREEN}✔{Colors.ENDC} Re-initialized empty: {LABS_DIR}")

    UI.print_success("Project has been reset to its primitive state.")
    UI.print_info(f"Run '{Colors.CYAN}make ingest{Colors.ENDC}' followed by '{Colors.CYAN}make rebuild{Colors.ENDC}' to reconstruct your course.")
