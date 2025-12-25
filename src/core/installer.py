import os
import subprocess
import platform
from .ui import UI, Colors

def check_command(cmd):
    try:
        subprocess.run([cmd, "--version"], capture_output=True, check=True)
        return True
    except:
        return False

def cmd_setup():
    UI.print_header("Drifting Feynman: Environment Setup")

    os_name = platform.system()
    UI.print_info(f"Detected Platform: {os_name}")

    tools = {
        "cmake": "Building system",
        "git": "Version control & dependencies",
        "flex": "Lexical analyzer (PLT Labs)",
        "bison": "Parser generator (PLT Labs)",
        "insights": "C++ Insights (Educational Visualization)",
        "clang-format": "Code style enforcement"
    }

    missing = []

    UI.print_title("Checking Toolset Status...")
    for tool, desc in tools.items():
        # 'insights' might be named 'cppinsights' on some systems
        cmd_name = "cppinsights" if tool == "insights" else tool
        status = check_command(cmd_name)

        # Redundancy check for insights
        if tool == "insights" and not status:
            status = check_command("insights")

        icon = f"{Colors.GREEN}✓{Colors.ENDC}" if status else f"{Colors.RED}✗{Colors.ENDC}"
        print(f"  {icon} {tool:<15} : {desc}")

        if not status:
            missing.append(tool)

    # vcpkg is special
    vcpkg_status = check_command("vcpkg")
    icon = f"{Colors.GREEN}✓{Colors.ENDC}" if vcpkg_status else f"{Colors.RED}✗{Colors.ENDC}"
    print(f"  {icon} {'vcpkg':<15} : C++ Library Manager")
    if not vcpkg_status:
        missing.append("vcpkg")

    if not missing:
        print()
        UI.print_success("All necessary tools found! You are ready for Drifting Feynman.")
        return

    print()
    UI.print_warning(f"Found {len(missing)} missing tools.")

    if os_name == "Darwin": # macOS
        UI.print_title("Recommended installation for macOS (Homebrew):")
        brew_cmd = "brew install cmake flex bison cppinsights clang-format"
        print(f"  {Colors.CYAN}{brew_cmd}{Colors.ENDC}")

    elif os_name == "Linux":
        UI.print_title("Recommended installation for Linux (Ubuntu/Debian):")
        apt_cmd = "sudo apt update && sudo apt install cmake flex bison clang-format"
        print(f"  {Colors.CYAN}{apt_cmd}{Colors.ENDC}")
        print(f"  Note: 'perf' is also recommended for profiling: {Colors.CYAN}sudo apt install linux-tools-generic{Colors.ENDC}")
        UI.print_info("C++ Insights may need manual installation on some Linux distributions.")

    if "vcpkg" in missing:
        UI.print_title("vcpkg Installation:")
        print("  vcpkg is best installed by cloning it to your home directory:")
        print(f"  {Colors.CYAN}git clone https://github.com/microsoft/vcpkg.git ~/vcpkg{Colors.ENDC}")
        print(f"  {Colors.CYAN}~/vcpkg/bootstrap-vcpkg.sh{Colors.ENDC}")
        print("  Then add it to your PATH or set VCPKG_ROOT.")

    print()
    UI.print_info("Please install the missing tools and run 'make setup' again to verify.")
