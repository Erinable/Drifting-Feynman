import argparse
import sys
import os

# Ensure we can import from src
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.core.ui import UI, Colors
from src.core.metadata import (get_all_labs, load_lab_metadata, load_progress,
                               calculate_stats, get_player_title, check_prerequisites,
                               get_topics_for_area_query, get_lab_context,
                               get_next_recommended_lab, load_knowledge, load_curriculum, LABS_DIR)
from src.core.grader import check_single_lab
from src.core.authoring import (cmd_create, cmd_lint, cmd_sync, cmd_roadmap,
                                cmd_rebuild, cmd_publish, cmd_dist, cmd_ingest_syllabus,
                                cmd_reset)
from src.core.insights import cmd_insight
from src.core.installer import cmd_setup

def cmd_grade(args):
    target = args.lab
    asan = getattr(args, "asan", False)
    tsan = getattr(args, "tsan", False)
    trace = getattr(args, "trace", False)

    if target == "all":
        labs = get_all_labs()
        quiet = True
    else:
        labs = [target]
        quiet = False

    summary = []
    for lab in labs:
        missing = check_prerequisites(lab)
        if missing:
            UI.print_warning(f"实验 {lab} 已锁定。请先完成: {', '.join(missing)}")
            continue
        res = check_single_lab(lab, quiet=quiet, asan=asan, tsan=tsan, trace=trace)
        if res:
            summary.append((lab, res))

    print("\n" + "="*45)
    UI.print_table_row(f"{Colors.BOLD}LAB NAME{Colors.ENDC}", f"{Colors.BOLD}SCORE{Colors.ENDC}")
    UI.print_divider()
    total_passed = 0
    total_tests = 0
    for lab, res in summary:
        status = f"{res['passed']}/{res['total']}"
        UI.print_table_row(lab, status)
        total_passed += res['passed']
        total_tests += res['total']
    UI.print_divider()
    UI.print_table_row(f"{Colors.BOLD}OVERALL{Colors.ENDC}", f"{total_passed}/{total_tests}")
    print("="*45 + "\n")

def cmd_list(args):
    chapter_query = args.chapter.lower() if args.chapter else "all"
    stats = calculate_stats()
    curriculum = load_curriculum()

    if not curriculum:
        UI.print_warning("尚未导入任何实验。请运行 'make ingest'。")
        return

    # --- Mode 1: Summary View (All Chapters) ---
    if chapter_query == "all":
        UI.print_header("课程进度概览 (Curriculum Overview)")

        headers = ["章节名称 (Chapter)", "实验进度 (Labs)", "经验奖励 (XP)", "完成度 (%)"]
        rows = []

        for area_id, data in stats["area_mastery"].items():
            pct = (data["earned_xp"] / data["total_xp"] * 100) if data["total_xp"] > 0 else 0
            color = Colors.GREEN if pct == 100 else Colors.CYAN

            rows.append([
                data["title"],
                f"{data['passed_labs']} / {data['total_labs']}",
                f"{data['earned_xp']} / {data['total_xp']} XP",
                f"{color}{pct:3.0f}%{Colors.ENDC}"
            ])

        UI.print_table(headers, rows)
        print()
        UI.print_info(f"总体统计: 已通关 {stats['completed_count']}/{stats['total_count']} 个实验 | 总经验: {stats['total_xp']} / {stats['max_xp']} XP")
        UI.print_progress_bar(stats['total_xp'], stats['max_xp'])
        print(f"提示: 使用 '{Colors.CYAN}make list chapter=\"章节名\"{Colors.ENDC}' 进入章节查看详情。")
        return

    # --- Mode 2: Chapter View (Detail) ---
    target_area = None
    for area_id, data in stats["area_mastery"].items():
        if chapter_query in data["title"].lower() or chapter_query in area_id.lower():
            target_area = data["title"]
            break

    if not target_area:
        UI.print_fail(f"未找到章节: '{args.chapter}'")
        available = [data["title"] for data in stats["area_mastery"].values()]
        print(f"  {Colors.YELLOW}可用章节: {', '.join(available)}{Colors.ENDC}")
        return

    UI.print_header(f"章节详情: {target_area}")

    progress = load_progress()
    completed = progress.get("completed_labs", [])

    headers = ["状态 (Status)", "ID", "难度", "奖励", "实验标题 (Title)"]
    rows = []

    area_xp_earned = 0
    area_xp_total = 0

    for meta in curriculum:
        if meta.get("area") != target_area: continue

        lab_id = meta["id"]
        xp = meta.get("xp", 100)
        area_xp_total += xp

        if lab_id in completed:
            status = f"{Colors.GREEN}✅ 已完成{Colors.ENDC}"
            area_xp_earned += xp
        else:
            missing = check_prerequisites(lab_id)
            if missing:
                status = f"{Colors.RED}🔒 已锁定 (Locked){Colors.ENDC}"
            else:
                status = f"{Colors.YELLOW}⏳ 待挑战{Colors.ENDC}"

        diff_val = int(meta.get("difficulty", 1))
        diff_stars = "★" * min(5, diff_val) + "☆" * max(0, 5 - diff_val)
        diff_color = Colors.RED if diff_val >= 4 else Colors.CYAN

        rows.append([
            status,
            lab_id,
            f"{diff_color}{diff_stars}{Colors.ENDC}",
            f"{Colors.YELLOW}{xp} XP{Colors.ENDC}",
            meta['title']
        ])

    UI.print_table(headers, rows)
    print()
    UI.print_info(f"章节统计: {area_xp_earned} / {area_xp_total} XP")
    UI.print_progress_bar(area_xp_earned, area_xp_total)
    print(f"提示: 输入 '{Colors.CYAN}make list{Colors.ENDC}' 返回总概览。")

def cmd_help(args):
    target = args.lab
    progress = load_progress()
    completed = progress.get("completed_labs", [])
    stats = calculate_stats()

    if target == "all":
        UI.print_header("Drifting Feynman - C++ 学习实验平台")
        UI.print_info(f"当前阶段: {Colors.BOLD}{get_player_title(stats['level'])}{Colors.ENDC} (Lv.{stats['level']})")
        UI.print_progress_bar(stats['completed_count'], stats['total_count'])

        # Student Section
        print(f"\n{Colors.CYAN}{Colors.BOLD}🎓 学生手册 (Student Guide){Colors.ENDC}")
        UI.print_table(["命令 (Command)", "功能说明 (Description)"], [
            ["make setup", "一键检查并引导环境工具链安装"],
            ["make help", "查看进度与命令指引"],
            ["make list", "查看完整课程目录与奖励"],
            ["make profile", "查看个人卡片与技能地图"],
            ["make search query=xxx", "搜索知识点 (匹配 Areas/Tags)"],
            ["make browse", "全景探索知识图谱"],
            ["make insight lab=<id>", "可视化 C++ 模板展开 (Insights)"],
            ["make next", "智能推荐下一个实验"],
            ["make start lab=<id>", "开启新实验并显示指引"],
            ["make grade lab=x [TRACE=1]", "运行测试 (支持 TRACE=1 开启轨迹轨迹)"]
        ])

        # Author Section (Only if curriculum.json exists, i.e., in authoring mode)
        if os.path.exists("curriculum.json"):
            print(f"\n{Colors.YELLOW}{Colors.BOLD}🛠️  工具链 (Authoring Studio){Colors.ENDC}")
            UI.print_table(["命令 (Command)", "功能说明 (Description)"], [
                ["make roadmap", "策划看板：查看大纲进度"],
                ["make ingest", "大纲导入：从草稿同步至路线图 (Blueprint)"],
                ["make rebuild", "物化重建：从大纲蓝图同步物理文件夹"],
                ["make sync", "自动校准：双向对齐大纲、Lab 元数据与知识地图"],
                ["make create lab=<id>", "快速生成标准化实验模版 (支持 CUDA/SIMD)"],
                ["make publish lab=<id>", "出版准入：逻辑验证并发布实验"],
                ["make dist", "课程分发：打包生产纯净学生版本"],
                ["make clean-dist", "清理分发：移除导出的 dist 目录"],
                ["make lint", "质量检查：结构与内容严苛校验"],
                ["make format", "统一代码风格 (Clang-format)"]
            ])

        print(f"\n{Colors.CYAN}提示: 输入 '{Colors.BOLD}make list{Colors.ENDC}' 查看课程任务列表。{Colors.ENDC}\n")
    else:
        meta = load_lab_metadata(target)
        # 17.3: Strict Admission Filter for Students
        if meta.get("status") != "published":
            UI.print_fail(f"实验 '{target}' 尚未发布。")
            UI.print_info("这是作者正在编写中的课程，暂不开放给学生。")
            return

        area, topic = get_lab_context(target)
        UI.print_header(f"实验详情: {meta['title']}")
        # Metrics Row
        diff_val = int(meta.get("difficulty", 1))
        diff_stars = "★" * min(5, diff_val) + "☆" * max(0, 5 - diff_val)
        print(f"{Colors.BOLD}难度:{Colors.ENDC} {Colors.CYAN}{diff_stars}{Colors.ENDC} ({diff_val}/5)  "
              f"{Colors.BOLD}奖励:{Colors.ENDC} {Colors.YELLOW}{meta.get('xp', 0)} XP{Colors.ENDC}")
        if area:
            print(f"{Colors.BOLD}位置 (Context):{Colors.ENDC} {Colors.CYAN}{area} > {topic}{Colors.ENDC}")

        print(f"\n{Colors.BOLD}目标 (Goal):{Colors.ENDC}")
        print(f"  {meta.get('goal', 'No description available.')}")
        UI.print_divider(70)
        print(f"{Colors.BOLD}操作指引 (Workflow):{Colors.ENDC}")
        print(f"  1. 编辑代码: {Colors.CYAN}labs/{target}/solution.cpp{Colors.ENDC}")
        print(f"  2. 运行测试: {Colors.CYAN}make grade lab={target}{Colors.ENDC}")
        print("="*70 + "\n")

def cmd_start(args):
    target = args.lab
    missing = check_prerequisites(target)
    if missing:
        UI.print_fail(f"无法开始实验 '{target}'。")
        print(f"  {Colors.YELLOW}原因: 先修实验未通过。{Colors.ENDC}")
        print(f"  {Colors.BOLD}请先完成: {Colors.CYAN}{', '.join(missing)}{Colors.ENDC}")
        return

    meta = load_lab_metadata(target)

    # Starter Kit Initialization
    import shutil
    starter_dir = os.path.join(LABS_DIR, target, "starter")
    if os.path.exists(starter_dir):
        UI.print_info(f"正在初始化实验环境 (Starter Kit)...")
        for item in os.listdir(starter_dir):
            s = os.path.join(starter_dir, item)
            d = os.path.join(LABS_DIR, target, item)
            if os.path.isdir(s):
                if not os.path.exists(d):
                    shutil.copytree(s, d)
                    print(f"  {Colors.GREEN}✔{Colors.ENDC} Created directory: {item}/")
                else:
                    # Sync files into existing directory
                    for subitem in os.listdir(s):
                        ss = os.path.join(s, subitem)
                        dd = os.path.join(d, subitem)
                        if not os.path.exists(dd):
                            if os.path.isdir(ss):
                                shutil.copytree(ss, dd)
                            else:
                                shutil.copy2(ss, dd)
                            print(f"  {Colors.GREEN}✔{Colors.ENDC} Created: {item}/{subitem}")
            else:
                if not os.path.exists(d):
                    shutil.copy2(s, d)
                    print(f"  {Colors.GREEN}✔{Colors.ENDC} Created: {item}")
    else:
        # If no starter dir, assume the lab is already scaffolded (Standard for CMake dist)
        pass

    print(f"\n🚀 {Colors.BOLD}{Colors.BLUE}开始实验: {meta['title']}{Colors.ENDC} 🚀")
    UI.print_divider(70)

    build_type = meta.get("build_config", {}).get("type", "simple")
    if build_type == "cmake":
        UI.print_info(f"代码目录: labs/{target}/src/")
    else:
        UI.print_info(f"代码文件: labs/{target}/solution.cpp")

    print(f"提示: 修改完代码后，输入 '{Colors.CYAN}make grade lab={target}{Colors.ENDC}' 来验证结果吧！\n")

def cmd_format(args):
    target = args.lab
    labs = get_all_labs() if target == "all" else [target]

    import subprocess
    try:
        subprocess.run(["clang-format", "--version"], capture_output=True, check=True)
    except:
        UI.print_fail("'clang-format' not found. Please install it.")
        return

    found = False
    for lab in labs:
        lab_path = os.path.join("labs", lab)
        if not os.path.exists(lab_path): continue
        cpp_files = [os.path.join(lab_path, f) for f in os.listdir(lab_path) if f.endswith(".cpp")]
        for f in cpp_files:
            found = True
            print(f"Formatting {f}...")
            subprocess.run(["clang-format", "-i", f])
    UI.print_success("Done.\n")

def cmd_profile(args):
    stats = calculate_stats()
    title = get_player_title(stats['level'])
    UI.print_player_card(stats, title)

def cmd_search(args):
    query = args.query.lower()
    expanded_topics, matched_areas = get_topics_for_area_query(query)

    labs = get_all_labs()
    results = []

    for lab in labs:
        meta = load_lab_metadata(lab)
        tags = [t.lower() for t in meta.get("tags", [])]
        title = meta.get("title", "").lower()
        goal = meta.get("goal", "").lower()

        # 1. Direct match (ID, Title, Goal, or specific Tag)
        match_reason = ""
        if (query in lab.lower() or query in title or query in goal or any(query in t for t in tags)):
            match_reason = "直接匹配 (Direct Match)"

        # 2. Hierarchical match (if query matched an Area in knowledge.json)
        elif any(t in expanded_topics for t in tags):
            match_reason = f"分层匹配: {matched_areas[0]}" if matched_areas else "分层匹配"

        if match_reason:
            results.append((lab, meta['title'], match_reason))

    if not results:
        UI.print_warning(f"No labs found matching '{query}'.")
        return

    UI.print_header(f"搜索结果: '{query}'")
    headers = ["ID", "标题 (Title)", "匹配类型 (Match Type)"]
    rows = []
    for lab, title, reason in results:
        rows.append([lab, title, f"{Colors.CYAN}{reason}{Colors.ENDC}"])

    UI.print_table(headers, rows)
    print(f"\n找到 {len(results)} 个匹配项。")

def cmd_next(args):
    next_lab = get_next_recommended_lab()
    if next_lab:
        meta = load_lab_metadata(next_lab)
        # Ensure the recommended lab is published
        if meta.get("status") != "published":
            next_lab = None # Fallback if recommendation isn't published yet

    if not next_lab:
        UI.print_success("所有实验已完成！太棒了，你已经通关了当前所有知识点。")
        return

    meta = load_lab_metadata(next_lab)
    UI.print_header("智能推荐: 下一个挑战")
    print(f"根据你的当前进度，系统推荐你挑战:")
    print(f"\n  {Colors.BOLD}{Colors.CYAN}{next_lab}{Colors.ENDC} : {meta['title']}")
    print(f"  重要性: {Colors.YELLOW}{'★' * int(meta.get('importance', 1.0) * 5)}{Colors.ENDC}")
    print(f"\n输入 '{Colors.GREEN}make start lab={next_lab}{Colors.ENDC}' 立即开始挑战！")

def cmd_browse(args):
    knowledge = load_knowledge()
    progress = load_progress()
    completed = progress.get("completed_labs", [])
    all_labs = get_all_labs()

    UI.print_header("知识图谱全景 (Knowledge Browser)")

    for area in knowledge.get("areas", []):
        # Calculate unique labs in this area to find unique XP total
        area_labs = set()
        for topic in area.get("topics", []):
            for lab in all_labs:
                meta = load_lab_metadata(lab)
                if topic in meta.get("tags", []) and meta.get("status") == "published":
                    area_labs.add(lab)

        area_xp = sum(load_lab_metadata(l).get("xp", 0) for l in area_labs)

        area_title = f"{Colors.BOLD}{Colors.YELLOW}{area['title']}{Colors.ENDC}"
        print(f"\n{area_title} {Colors.YELLOW}({area_xp} XP 总计){Colors.ENDC}")
        print("-" * 50)

        for topic in area.get("topics", []):
            # Find labs with this topic
            topic_labs = []
            for lab in all_labs:
                meta = load_lab_metadata(lab)
                if topic in meta.get("tags", []) and meta.get("status") == "published":
                    topic_labs.append(lab)

            if not topic_labs: continue

            done_count = len([l for l in topic_labs if l in completed])
            status_color = Colors.GREEN if done_count == len(topic_labs) else Colors.CYAN

            topic_label = UI.align_text(f"  • {topic}", 25)
            progress_label = UI.align_text(f"[{done_count}/{len(topic_labs)}]", 8)
            print(f"{topic_label} {status_color}{progress_label}{Colors.ENDC}")
    print()

def main():
    parser = argparse.ArgumentParser(description="Drifting Feynman - C++ Learning CLI")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Student Subcommands
    p_grade = subparsers.add_parser("grade", help="Check lab results")
    p_grade.add_argument("lab", nargs="?", default="all", help="Lab ID or 'all'")
    p_grade.add_argument("--asan", action="store_true", help="Enable AddressSanitizer")
    p_grade.add_argument("--tsan", action="store_true", help="Enable ThreadSanitizer")
    p_grade.add_argument("--trace", action="store_true", help="Enable Concurrency Tracing")

    p_test = subparsers.add_parser("test", help="Alias for 'grade'")
    p_test.add_argument("lab", nargs="?", default="all", help="Lab ID or 'all'")
    p_test.add_argument("--asan", action="store_true", help="Enable AddressSanitizer")
    p_test.add_argument("--tsan", action="store_true", help="Enable ThreadSanitizer")
    p_test.add_argument("--trace", action="store_true", help="Enable Concurrency Tracing")

    p_help = subparsers.add_parser("help", help="Show lab info")
    p_help.add_argument("lab", nargs="?", default="all", help="Lab ID or 'all'")

    p_start = subparsers.add_parser("start", help="Start a new lab")
    p_start.add_argument("lab", help="Lab ID to start")

    p_format = subparsers.add_parser("format", help="Format code style")
    p_format.add_argument("lab", nargs="?", default="all", help="Lab ID or 'all'")

    p_list = subparsers.add_parser("list", help="View curriculum roadmap summary or chapter details")
    p_list.add_argument("lab", nargs="?", default="all", help="Position argument (all/lab id)")
    p_list.add_argument("--chapter", help="Chapter title to focus on")
    p_profile = subparsers.add_parser("profile", help="View your player profile")

    p_search = subparsers.add_parser("search", help="Search labs by keywords or tags")
    p_search.add_argument("query", help="Keyword or tag to search for")

    subparsers.add_parser("next", help="Recommend next lab")
    subparsers.add_parser("browse", help="Browse knowledge map")

    p_insight = subparsers.add_parser("insight", help="[Educational] Visualize C++ template expansion")
    p_insight.add_argument("lab", help="Lab ID to analyze")

    subparsers.add_parser("setup", help="Verify and install system dependencies")

    # Author Subcommands
    p_create = subparsers.add_parser("create", help="[Author] Create a new lab")
    p_create.add_argument("lab_id", help="New lab ID")
    p_create.add_argument("--builder", default="simple", choices=["simple", "cmake", "bazel"], help="Build system template (simple, cmake, bazel)")

    p_lint = subparsers.add_parser("lint", help="[Author] Validate lab structure")
    p_lint.add_argument("lab", nargs="?", default="all", help="Lab ID or 'all'")

    p_sync = subparsers.add_parser("sync", help="[Author] Sync lab tags to knowledge.json")
    p_sync.add_argument("--purge", action="store_true", help="Remove orphaned topics")

    subparsers.add_parser("roadmap", help="[Author] View curriculum roadmap")
    subparsers.add_parser("rebuild", help="[Author] Rebuild labs from roadmap")

    p_pub = subparsers.add_parser("publish", help="[Author] Publish a lab")
    p_pub.add_argument("lab_id", help="Lab ID to publish")

    p_ingest = subparsers.add_parser("ingest", help="[Author] Ingest syllabus from Markdown")
    p_ingest.add_argument("lab", nargs="?", default="all", help="Source markdown file (default syllabus.md)")
    subparsers.add_parser("dist", help="[Author] Package curriculum for distribution")
    subparsers.add_parser("reset", help="[Author] Deep reset: Purge all generated labs and metadata")

    args = parser.parse_args()

    if args.command in ["grade", "test"]: cmd_grade(args)
    elif args.command == "help": cmd_help(args)
    elif args.command == "list": cmd_list(args)
    elif args.command == "start": cmd_start(args)
    elif args.command == "format": cmd_format(args)
    elif args.command == "profile": cmd_profile(args)
    elif args.command == "search": cmd_search(args)
    elif args.command == "next": cmd_next(args)
    elif args.command == "browse": cmd_browse(args)
    elif args.command == "insight": cmd_insight(args.lab)
    elif args.command == "setup": cmd_setup()
    elif args.command == "create": cmd_create(args.lab_id, args.builder)
    elif args.command == "lint": cmd_lint(args.lab)
    elif args.command == "sync": cmd_sync(args.purge)
    elif args.command == "roadmap": cmd_roadmap()
    elif args.command == "ingest":
        source = args.lab if args.lab != "all" else "syllabus.md"
        cmd_ingest_syllabus(source)
    elif args.command == "rebuild": cmd_rebuild()
    elif args.command == "publish": cmd_publish(args.lab_id)
    elif args.command == "dist": cmd_dist()
    elif args.command == "reset": cmd_reset()
    else: parser.print_help()

if __name__ == "__main__":
    main()
