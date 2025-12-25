import os
import json
import subprocess
import shutil
import abc
from .ui import UI, Colors
from .metadata import LABS_DIR, save_progress, load_lab_metadata

# ==========================================
# Abstract Base Classes
# ==========================================

class LabBuilder(abc.ABC):
    @abc.abstractmethod
    def build(self, lab_path, config, quiet=False):
        """
        Build the lab.
        Returns: val (verified_verify_mode), (success, artifact_path, error_msg)
        """
        pass

class LabTester(abc.ABC):
    @abc.abstractmethod
    def run(self, lab_path, artifact_path, config, quiet=False):
        """
        Run the tests on the built artifact.
        Returns: (passed_count, total_count, error_msg)
        """
        pass

# ==========================================
# Builder Implementations
# ==========================================

class SimpleBuilder(LabBuilder):
    def build(self, lab_path, config, quiet=False):
        executable = os.path.join(lab_path, "solution.out")
        verify_mode = config.get("verify_mode", False)

        # Determine source files
        all_files = os.listdir(lab_path)

        if verify_mode:
            # In verify mode, use reference_solution.cpp
            cpp_files = [os.path.join(lab_path, f) for f in all_files if f.startswith("reference_") and f.endswith(".cpp")]
            if not cpp_files:
                return False, None, "No reference_*.cpp files found for verification"
        else:
            # Normal mode: use student's solution
            cpp_files = [os.path.join(lab_path, f) for f in all_files if f.endswith(".cpp") and not f.startswith("reference_")]

        if not cpp_files:
            return False, None, "No .cpp files found"

        cmd = ["clang++", "-std=c++17", "-Wall", "-Wextra", "-Wpedantic", "-o", executable] + cpp_files

        # Optional ASan/TSan
        if config.get("asan", False):
            cmd += ["-fsanitize=address", "-g"]
        if config.get("tsan", False):
            cmd += ["-fsanitize=thread", "-g"]

        if not quiet:
            print(f"  {Colors.CYAN}Compiling: {' '.join(cpp_files)}{Colors.ENDC}")

        res = subprocess.run(cmd, capture_output=True, text=True)

        if res.returncode != 0:
            return False, None, res.stderr

        return True, executable, None

class CMakeBuilder(LabBuilder):
    def _detect_generator(self):
        """Detect available CMake generator. Prefer Ninja, fallback to Make."""
        try:
            res = subprocess.run(["ninja", "--version"], capture_output=True, text=True)
            if res.returncode == 0:
                return "Ninja"
        except FileNotFoundError:
            pass
        return "Unix Makefiles"

    def build(self, lab_path, config, quiet=False):
        build_dir = os.path.join(lab_path, "build")

        # Detect best generator
        generator = self._detect_generator()

        # 1. Configure
        config_cmd = ["cmake", "-G", generator, "-B", build_dir, "."]

        # Toolchain support (e.g. vcpkg)
        if config.get("cmake_toolchain"):
            config_cmd.append(f"-DCMAKE_TOOLCHAIN_FILE={config['cmake_toolchain']}")
            if not quiet:
                print(f"  {Colors.BLUE}Toolchain: {config['cmake_toolchain']}{Colors.ENDC}")

        # Handle Verification Mode (for publishing)
        if config.get("verify_mode"):
            config_cmd.append("-DVERIFY_MODE=ON")

        # Optional Sanitizers
        if config.get("asan"):
            config_cmd.append("-DCMAKE_CXX_FLAGS=-fsanitize=address -g")
            config_cmd.append("-DCMAKE_EXE_LINKER_FLAGS=-fsanitize=address")
        if config.get("tsan"):
            config_cmd.append("-DCMAKE_CXX_FLAGS=-fsanitize=thread -g")
            config_cmd.append("-DCMAKE_EXE_LINKER_FLAGS=-fsanitize=thread")

        # Append extra cmake args
        cmake_args = config.get("cmake_args", [])
        config_cmd.extend(cmake_args)

        if not quiet:
            print(f"  {Colors.CYAN}Generator: {generator}{Colors.ENDC}")
            print(f"  {Colors.CYAN}Configuring: {' '.join(config_cmd)}{Colors.ENDC}")

        res_conf = subprocess.run(config_cmd, cwd=lab_path, capture_output=True, text=True)
        if res_conf.returncode != 0:
            return False, None, f"CMake Configure Failed:\n{res_conf.stderr}"

        # 2. Build
        build_cmd = ["cmake", "--build", build_dir]
        if not quiet:
            print(f"  {Colors.CYAN}Building: {' '.join(build_cmd)}{Colors.ENDC}")

        res_build = subprocess.run(build_cmd, cwd=lab_path, capture_output=True, text=True)
        if res_build.returncode != 0:
            return False, None, f"CMake Build Failed:\n{res_build.stderr}"

        # Find the executable
        # The target name is defined in config or defaults to 'main'
        target_name = config.get("target", "main")
        executable = os.path.join(build_dir, target_name)

        if not os.path.exists(executable):
            # Try finding it recursively if output path is tricky
            found = False
            for root, dirs, files in os.walk(build_dir):
                if target_name in files:
                    executable = os.path.join(root, target_name)
                    found = True
                    break
            if not found:
                return False, None, f"Build succeeded but executable '{target_name}' not found."

        return True, executable, None

class BazelBuilder(LabBuilder):
    def build(self, lab_path, config, quiet=False):
        # Default target is //... or specified
        target = config.get("target", "//...")

        cmd = ["bazel", "build", target]
        bazel_args = config.get("bazel_args", [])
        cmd.extend(bazel_args)

        if not quiet:
            print(f"  {Colors.CYAN}Bazel Building: {target}{Colors.ENDC}")

        res = subprocess.run(cmd, cwd=lab_path, capture_output=True, text=True)
        if res.returncode != 0:
            return False, None, f"Bazel Build Failed:\n{res.stderr}"

        # Locating Bazel output is tricky (bazel-bin).
        # We assume the user knows the binary path or we map //foo:bar to bazel-bin/foo/bar
        # For simplicity, if target is specific like //:main, we look in bazel-bin/main

        # Heuristic: convert //path:target to bazel-bin/path/target
        normalized = target.lstrip("/").replace(":", "/")
        executable = os.path.join(lab_path, "bazel-bin", normalized)

        if target == "//...":
             # Cannot run logic on wildcard yet
             return True, "BAZEL_WILDCARD_SUCCESS", None

        return True, executable, None

# ==========================================
# Tester Implementations
# ==========================================

class StdIOTester(LabTester):
    def run(self, lab_path, artifact_path, config, quiet=False):
        tests_path = os.path.join(lab_path, config.get("cases", "tests.json"))
        if not os.path.exists(tests_path):
             return 0, 0, "tests.json not found"

        with open(tests_path, "r", encoding="utf-8") as f:
            tests = json.load(f)

        passed = 0
        total = len(tests)

        if not quiet:
            UI.print_title(f"Running {total} StdIO Tests")

        for i, test in enumerate(tests):
            input_data = test.get("input", "")
            expected_output = str(test.get("output", "")).strip()

            try:
                env = os.environ.copy()
                if config.get("asan", False):
                    env["ASAN_OPTIONS"] = "detect_leaks=1:color=always"
                if config.get("trace", False):
                    env["DF_TRACE_FILE"] = os.path.join(lab_path, "trace.json")

                # Run
                res = subprocess.run([artifact_path], input=input_data, capture_output=True, text=True, timeout=5, env=env)
                actual = res.stdout.strip()

                if res.returncode == 0 and actual == expected_output:
                     if not quiet: print(f"Test {i+1}: {Colors.GREEN}PASS{Colors.ENDC}")
                     passed += 1
                else:
                     if not quiet:
                         UI.print_fail(f"Test {i+1}: FAIL")
                         print(f"  Expected: {expected_output}")
                         print(f"  Actual:   {actual}")
                         if res.stderr: print(f"  Stderr:   {res.stderr}")
            except Exception as e:
                if not quiet: UI.print_fail(f"Test {i+1}: ERROR {e}")

        return passed, total, None

class GTestTester(LabTester):
    def run(self, lab_path, artifact_path, config, quiet=False):
        # GTEST just runs the binary. It returns 0 on success.
        # We can parse the XML output for detailed stats if we want.

        if not quiet:
            UI.print_title("Running GTests")

        env = os.environ.copy()
        # Disable color for reliable parsing
        env["GTEST_COLOR"] = "no"
        if config.get("trace", False):
            env["DF_TRACE_FILE"] = os.path.join(lab_path, "trace.json")

        res = subprocess.run([artifact_path], capture_output=True, text=True, env=env)

        output = res.stdout + res.stderr
        if not quiet:
            print(output)

        # Parse GTest output
        # [  PASSED  ] 2 tests.
        # [  FAILED  ] 0 tests.
        import re

        # Handle both "1 test." and "2 tests."
        pass_match = re.search(r"\[\s+PASSED\s+\]\s+(\d+)\s+tests?", output)
        fail_match = re.search(r"\[\s+FAILED\s+\]\s+(\d+)\s+tests?", output)

        p = int(pass_match.group(1)) if pass_match else 0
        f = int(fail_match.group(1)) if fail_match else 0

        if res.returncode != 0 and f == 0:
            # Crash without gtest report
            return 0, 1, "GTest Binary Crashed or Failed"

        return p, p + f, None

class PyTestTester(LabTester):
    def run(self, lab_path, artifact_path, config, quiet=False):
        # Artifact is usually a .so file. We ignore it and run pytest in the dir.
        if not quiet:
            UI.print_title("Running PyTest")

        res = subprocess.run(["pytest", "."], cwd=lab_path, capture_output=True, text=True)
        if not quiet:
            print(res.stdout)
            if res.stderr: print(res.stderr)

        # Parse pytest output
        # 2 passed in 0.01s
        passed = 0
        total = 0

        import re
        # "2 passed, 1 failed in 0.12s"
        matches = re.search(r"(?:(\d+) passed)?(?:, )?(?:(\d+) failed)?", res.stdout.splitlines()[-1])
        if matches:
             p_str = matches.group(1)
             f_str = matches.group(2)
             if p_str: passed = int(p_str)
             failed = int(f_str) if f_str else 0
             total = passed + failed

        return passed, total, None

class BenchmarkTester(LabTester):
    """
    Performance-based tester that measures execution time.
    Config options:
    - max_time_ms: Maximum allowed execution time in milliseconds
    - iterations: Number of iterations to run (default: 5)
    - warmup: Number of warmup iterations (default: 1)
    - input: Optional input data to pipe to the program
    """

    def run(self, lab_path, artifact_path, config, quiet=False):
        import time

        max_time_ms = config.get("max_time_ms", 1000)
        iterations = config.get("iterations", 5)
        warmup = config.get("warmup", 1)
        input_data = config.get("input", "")
        prof_metric = config.get("prof") # e.g. "cache-misses", "instructions"

        if not quiet:
            UI.print_title(f"Running Benchmark ({iterations} iterations, max {max_time_ms}ms)")

        times = []

        # Warmup runs
        for _ in range(warmup):
            subprocess.run([artifact_path], input=input_data, capture_output=True, text=True)

        # Timed runs
        for i in range(iterations):
            start = time.perf_counter()
            res = subprocess.run([artifact_path], input=input_data, capture_output=True, text=True)
            end = time.perf_counter()

            if res.returncode != 0:
                if not quiet:
                    UI.print_fail(f"Iteration {i+1}: Program crashed")
                    print(res.stderr)
                return 0, 1, "Program crashed during benchmark"

            elapsed_ms = (end - start) * 1000
            times.append(elapsed_ms)

            prof_result = ""
            if prof_metric:
                import platform
                if platform.system() == "Linux":
                    # Use perf stat for one iteration or average?
                    # For simplicity, we run a separate perf stat if it's the last iteration
                    if i == iterations - 1:
                        cmd = ["perf", "stat", "-e", prof_metric, artifact_path]
                        perf_res = subprocess.run(cmd, input=input_data, capture_output=True, text=True)
                        # Parse perf output (heuristic)
                        # Example: "      1,234,567      cache-misses"
                        match = re.search(fr"([\d,]+)\s+{prof_metric}", perf_res.stderr)
                        if match:
                            prof_result = f" | {prof_metric}: {match.group(1)}"
                else:
                    prof_result = f" | {prof_metric}: [N/A on {platform.system()}]"

            if not quiet:
                status = f"{Colors.GREEN}✓{Colors.ENDC}" if elapsed_ms <= max_time_ms else f"{Colors.RED}✗{Colors.ENDC}"
                print(f"  Iteration {i+1}: {elapsed_ms:.2f}ms {status}{prof_result}")

        avg_time = sum(times) / len(times)
        min_time = min(times)
        max_time = max(times)

        if not quiet:
            print(f"\n  {Colors.BOLD}Stats:{Colors.ENDC} avg={avg_time:.2f}ms, min={min_time:.2f}ms, max={max_time:.2f}ms")
            print(f"  {Colors.BOLD}Threshold:{Colors.ENDC} {max_time_ms}ms")

        # Pass if average time is within threshold
        passed = 1 if avg_time <= max_time_ms else 0

        if passed:
            if not quiet:
                UI.print_success(f"Benchmark passed! (avg {avg_time:.2f}ms <= {max_time_ms}ms)")
        else:
            if not quiet:
                UI.print_fail(f"Benchmark failed! (avg {avg_time:.2f}ms > {max_time_ms}ms)")

        return passed, 1, None

# ==========================================
# Factory
# ==========================================

def get_builder(config):
    t = config.get("type", "simple")
    if t == "cmake": return CMakeBuilder()
    if t == "bazel": return BazelBuilder()
    return SimpleBuilder()

def get_tester(config):
    t = config.get("type", "stdio")
    if t == "gtest": return GTestTester()
    if t == "pytest": return PyTestTester()
    if t == "benchmark": return BenchmarkTester()
    return StdIOTester()

# ==========================================
# Dependency Resolver
# ==========================================

class DependencyResolver:
    """
    Resolves external dependencies before build.
    Supports:
    - vcpkg (vcpkg.json manifest)
    - Conan (conanfile.txt)
    - Custom setup script (setup.sh / setup.py)
    """

    def resolve(self, lab_path, config, quiet=False):
        """
        Returns: (success: bool, error_msg: str or None, metadata: dict)
        """
        metadata = {}
        # Check for vcpkg.json
        vcpkg_manifest = os.path.join(lab_path, "vcpkg.json")
        if os.path.exists(vcpkg_manifest):
            success, err, vcpkg_meta = self._resolve_vcpkg(lab_path, quiet)
            if not success: return False, err, {}
            metadata.update(vcpkg_meta)

        # Check for conanfile.txt
        conanfile = os.path.join(lab_path, "conanfile.txt")
        if os.path.exists(conanfile):
            success, err = self._resolve_conan(lab_path, quiet)
            if not success: return False, err, {}

        # Check for custom setup script
        setup_sh = os.path.join(lab_path, "setup.sh")
        setup_py = os.path.join(lab_path, "setup.py")
        if os.path.exists(setup_sh):
            success, err = self._run_script(setup_sh, lab_path, quiet)
            if not success: return False, err, {}
        if os.path.exists(setup_py):
            success, err = self._run_script(["python3", setup_py], lab_path, quiet)
            if not success: return False, err, {}

        # No dependencies declared or all resolved - that's fine
        return True, None, metadata

    def _resolve_vcpkg(self, lab_path, quiet):
        if not quiet:
            UI.print_info("Resolving dependencies via vcpkg...")

        # Find vcpkg executable and root
        vcpkg_exe = shutil.which("vcpkg")
        vcpkg_root = os.environ.get("VCPKG_ROOT")

        if not vcpkg_exe:
            return False, "vcpkg not found in PATH.", {}

        if not vcpkg_root:
            try:
                # Try to get root from vcpkg itself
                res = subprocess.run([vcpkg_exe, "root"], capture_output=True, text=True, check=True)
                vcpkg_root = res.stdout.strip()
            except:
                # Fallback to common locations
                common_paths = ["/usr/local/share/vcpkg", "/opt/vcpkg", os.path.expanduser("~/vcpkg")]
                for p in common_paths:
                    if os.path.exists(p):
                        vcpkg_root = p
                        break

        if not vcpkg_root or not os.path.exists(vcpkg_root):
            return False, "vcpkg root not found. Please set VCPKG_ROOT environment variable.", {}

        toolchain_path = os.path.join(vcpkg_root, "scripts", "buildsystems", "vcpkg.cmake")
        if not os.path.exists(toolchain_path):
            return False, f"vcpkg toolchain file not found: {toolchain_path}", {}

        # Run vcpkg install in manifest mode
        # Default to host triplet for simplicity in this version
        import platform
        triplet = "x64-osx" if platform.system() == "Darwin" else "x64-linux"

        cmd = [vcpkg_exe, "install", "--triplet", triplet]
        res = subprocess.run(cmd, cwd=lab_path, capture_output=True, text=True)

        if res.returncode != 0:
            return False, f"vcpkg install failed:\n{res.stderr}", {}

        if not quiet:
            UI.print_success("vcpkg dependencies installed.")

        return True, None, {"cmake_toolchain": toolchain_path}

    def _resolve_conan(self, lab_path, quiet):
        if not quiet:
            UI.print_info("Resolving dependencies via Conan...")

        # Check if conan is available
        try:
            subprocess.run(["conan", "--version"], capture_output=True, check=True)
        except (FileNotFoundError, subprocess.CalledProcessError):
            return False, "Conan not found. Please install Conan: pip install conan"

        # Create build directory and run conan install
        build_dir = os.path.join(lab_path, "build")
        os.makedirs(build_dir, exist_ok=True)

        cmd = ["conan", "install", "..", "--output-folder=.", "--build=missing"]
        res = subprocess.run(cmd, cwd=build_dir, capture_output=True, text=True)

        if res.returncode != 0:
            return False, f"Conan install failed:\n{res.stderr}"

        if not quiet:
            UI.print_success("Conan dependencies installed.")
        return True, None

    def _run_script(self, cmd, lab_path, quiet):
        if isinstance(cmd, str):
            cmd = ["bash", cmd]

        if not quiet:
            UI.print_info(f"Running setup script: {cmd[-1]}...")

        res = subprocess.run(cmd, cwd=lab_path, capture_output=True, text=True)

        if res.returncode != 0:
            return False, f"Setup script failed:\n{res.stderr}"

        if not quiet:
            UI.print_success("Setup script completed.")
        return True, None

# ==========================================
# Static Analyzer
# ==========================================

class StaticAnalyzer:
    """
    Runs static analysis checks on student code.
    Supports:
    - forbidden_patterns: List of regex patterns that MUST NOT appear in code
    - required_patterns: List of regex patterns that MUST appear in code
    """

    def analyze(self, lab_path, config, quiet=False):
        """
        Returns: (passed: bool, errors: list[str])
        """
        import re
        import glob

        forbidden = config.get("forbidden_patterns", [])
        required = config.get("required_patterns", [])

        if not forbidden and not required:
            return True, []  # No constraints defined

        # Gather all student cpp files (exclude reference_*)
        cpp_files = glob.glob(os.path.join(lab_path, "*.cpp"))
        # Also check src/ subdirectory for CMake projects
        cpp_files += glob.glob(os.path.join(lab_path, "src", "*.cpp"))
        cpp_files = [f for f in cpp_files if not os.path.basename(f).startswith("reference_")]

        if not cpp_files:
            return True, []

        all_code = ""
        for f in cpp_files:
            with open(f, "r", encoding="utf-8") as fp:
                all_code += fp.read() + "\n"

        errors = []

        # Check forbidden patterns
        for pattern_def in forbidden:
            if isinstance(pattern_def, dict):
                pattern = pattern_def.get("pattern", "")
                message = pattern_def.get("message", f"禁止使用的模式: {pattern}")
            else:
                pattern = pattern_def
                message = f"禁止使用的模式: {pattern}"

            if re.search(pattern, all_code):
                errors.append(message)

        # Check required patterns
        for pattern_def in required:
            if isinstance(pattern_def, dict):
                pattern = pattern_def.get("pattern", "")
                message = pattern_def.get("message", f"必须使用的模式未找到: {pattern}")
            else:
                pattern = pattern_def
                message = f"必须使用的模式未找到: {pattern}"

            if not re.search(pattern, all_code):
                errors.append(message)

        if errors and not quiet:
            UI.print_title("Static Analysis Failed")
            for e in errors:
                print(f"  {Colors.RED}✗ {e}{Colors.ENDC}")

        return len(errors) == 0, errors

# ==========================================
# Main Coordinator
# ==========================================

def check_single_lab(lab_id, quiet=False, asan=False, tsan=False, trace=False, verify_mode=False):
    meta = load_lab_metadata(lab_id)
    lab_path = os.path.join(LABS_DIR, lab_id)

    if not os.path.exists(lab_path):
        UI.print_fail(f"Lab {lab_id} does not exist.")
        return None

    def print_tips(error_log, meta):
        tips = []
        tags = meta.get("tags", [])

        # Template Tips
        if "template" in error_log.lower() or "substitution failure" in error_log.lower():
            tips.append(f"Template issue detected? Try {Colors.CYAN}make insight lab={lab_id}{Colors.ENDC} to see expanded code.")

        # Concurrency Tips
        concurrency_tags = {"threading", "atomic", "mutex", "lock", "concurrency"}
        if any(t in tags for t in concurrency_tags):
            tips.append(f"Hard to debug races? Run {Colors.CYAN}make grade lab={lab_id} TRACE=1{Colors.ENDC} for execution traces.")
            if not tsan:
                tips.append(f"Tip: Use {Colors.CYAN}make grade lab={lab_id} TSAN=1{Colors.ENDC} for automated data race detection.")

        if tips:
            print(f"\n{Colors.BOLD}{Colors.YELLOW}💡 Educational Tips:{Colors.ENDC}")
            for tip in tips:
                print(f"  - {tip}")

    # Load Configs
    config = meta
    build_config = config.get("build_config", {"type": "simple"})
    test_config = config.get("test_config", {"type": "stdio"})
    static_config = config.get("static_analysis", {})
    deps_config = config.get("dependencies", {})

    # Overrides
    if asan: build_config["asan"] = True
    if asan: test_config["asan"] = True
    if tsan: build_config["tsan"] = True
    if tsan: test_config["tsan"] = True
    if trace: test_config["trace"] = True
    if verify_mode: build_config["verify_mode"] = True

    # -1. Resolve Dependencies (if any manifest files exist)
    resolver = DependencyResolver()
    success, err, dep_metadata = resolver.resolve(lab_path, deps_config, quiet=quiet)
    if not success:
        if not quiet:
            UI.print_fail("Dependency Resolution Failed")
            print(err)
        return {"passed": 0, "total": 0, "error": "Dependency Resolution Failed"}

    # Merge dependency metadata into build config
    build_config.update(dep_metadata)

    # 0. Static Analysis (Pre-build check) - Skip in verify_mode
    if static_config and not verify_mode:
        analyzer = StaticAnalyzer()
        passed, errors = analyzer.analyze(lab_path, static_config, quiet=quiet)
        if not passed:
            return {"passed": 0, "total": 1, "error": "Static Analysis Failed"}

    # 1. Build
    builder = get_builder(build_config)
    success, artifact, err = builder.build(lab_path, build_config, quiet=quiet)

    if not success:
        if not quiet:
            UI.print_fail("Build Failed")
            print(err)
            print_tips(err, meta)
        return {"passed": 0, "total": 0, "error": "Build Failed"}

    # 2. Test
    tester = get_tester(test_config)
    passed, total, err = tester.run(lab_path, artifact, test_config, quiet=quiet)

    if err:
        if not quiet: UI.print_fail(f"Testing Error: {err}")
        return {"passed": passed, "total": total, "error": err}

    # 3. Settlement
    if passed > 0 and passed == total:
         save_progress(lab_id)
         if not quiet:
            xp = meta.get("xp", 100)
            print(f"\n{Colors.YELLOW}{Colors.BOLD}🌟 Lab passed! ({passed}/{total}) 🌟{Colors.ENDC}")
            UI.print_success(f"XP Gained: +{xp}")

    if passed < total and not quiet:
        print_tips("", meta)

    return {"passed": passed, "total": total}
