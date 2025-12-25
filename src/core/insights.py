import os
import subprocess
from .ui import UI, Colors
from .metadata import load_lab_metadata, LABS_DIR

def cmd_insight(lab_id):
    meta = load_lab_metadata(lab_id)
    lab_path = os.path.join(LABS_DIR, lab_id)

    if not os.path.exists(lab_path):
        UI.print_fail(f"Lab '{lab_id}' not found.")
        return

    # Determine source file (prefer solution.cpp/cu)
    src_file = None
    build_config = meta.get("build_config", {})
    cuda_enabled = build_config.get("cuda") or "cuda" in meta.get("tags", [])
    ext = "cu" if cuda_enabled else "cpp"

    # Heuristic for source file
    potential_files = [
        os.path.join(lab_path, "src", f"solution.{ext}"),
        os.path.join(lab_path, f"solution.{ext}"),
        os.path.join(lab_path, "src", "reference_solution.cpp"), # Fallback
    ]

    for f in potential_files:
        if os.path.exists(f):
            src_file = f
            break

    if not src_file:
        UI.print_fail("Could not find a suitable source file for Insights.")
        return

    UI.print_info(f"Analyzing {src_file} with C++ Insights...")

    try:
        # Check if cppinsights is available
        # On some systems it might be 'insights' or 'cppinsights'
        cmd = ["insights", src_file, "--", "-std=c++17"]

        # Add include paths
        include_dir = os.path.join(lab_path, "include")
        if os.path.exists(include_dir):
            cmd.append(f"-I{include_dir}")

        res = subprocess.run(cmd, capture_output=True, text=True)

        if res.returncode == 0:
            UI.print_success("Analysis Complete!")
            print("-" * 40)
            print(res.stdout)
            print("-" * 40)
            UI.print_info("Tip: You can also use https://cppinsights.io for an interactive view.")
        else:
            UI.print_fail(f"C++ Insights failed:\n{res.stderr}")
            UI.print_info("Make sure 'cppinsights' is installed. (brew install cppinsights)")

    except FileNotFoundError:
        UI.print_fail("'insights' command not found.")
        UI.print_info("Please install C++ Insights: brew install cppinsights")
        UI.print_info("Or visit: https://cppinsights.io")
