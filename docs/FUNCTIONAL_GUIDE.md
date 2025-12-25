# Functional Guide: Getting Started

Drifting Feynman is designed to be a dual-purpose platform: a gamified learning environment for students and a high-efficiency factory for course authors.

## 1. The Student's Path (Learning Lifecycle)

### Step 1: Discover
Use **`make list`** to see the curriculum roadmap.
- Run `make list` for a high-level summary of chapters.
- Run `make list chapter="Basic Syntax"` to see the labs within a specific chapter.

### Step 2: Explore
Use **`make browse`** to view the **Thematic Knowledge Index**. This shows how labs correlate across different topics (e.g., Recursion, Memory).
Use **`make next`** for an AI-suggested next lab based on your prerequisites.

### Step 3: Challenge
Use **`make start lab=<id>`** to begin an experiment. The system will:
1. Verify prerequisites.
2. Scaffold necessary starter code.
3. Display lab goals and instructions.

### Step 4: Validate
Edit `solution.cpp` in the lab folder, then run **`make grade lab=<id>`**.
- The system checks for correctness and memory safety (ASan).
- Success yields **XP**, progressing your Level and Title.

---

## 2. The Author's Path (Content Factory)

Authors work in a "Blueprints-First" mode to ensure large-scale consistency.

### Step 1: Draft
Edit **`syllabus.md`** in the root directory. This is the source of truth for your course's identity:
- **`# Course Title`**: The first H1 header becomes the formal name of your course.
- **Introductory Text**: Any text between the Title and the first Chapter (H2) becomes the "Official Description" in the student manual.
- **`## Chapter Name`**: Use H2 headers for Knowledge Areas (Chapters).
- **`- [lab_id] Title`**: Define individual labs under each chapter.

### Step 2: Ingest
Run **`make ingest`**. This parses the Markdown syllabus and hydrates `curriculum.json` and `knowledge.json`, capturing your course's unique branding and roadmap.

### Step 3: Materialize
Run **`make rebuild`**. The system will create the physical directory structure for every lab defined in the syllabus that doesn't exist yet.

### Step 4: Author
Write the Lab README, starter code, and test cases in the corresponding `labs/<id>` folder.
- Use **`make format`** to keep the code clean.
- Use **`make lint`** to audit the lab's structure and metadata integrity.

### Step 5: Distribute
Run **`make dist`**. The system will package a "Purified Student Release" into the `dist/` directory, stripping out authoring tools, solution secrets, and internal blueprints.

---

## 3. Command Reference

| Command | Role | Description |
| :--- | :--- | :--- |
| `make help` | Student | Global help and progress summary. |
| `make profile` | Student | View achievement card and skill mastery chart. |
| `make search query=...` | Student | Search labs by tags, area, or keywords. |
| `make roadmap` | Author | View the authoring dashboard and status of all planned labs. |
| `make sync` | Author | Harmonize lab metadata, knowledge maps, and the roadmap. |
| `make publish lab=...` | Author | Run final validation and mark a lab as ready for students. |
| `make dist` | Author | Package curriculum for distribution into `dist/`. |
| `make clean-dist` | Author | Purge the exported distribution directory. |
| `make reset` | Author | **Nuclear Reset**: Purge all labs, metadata, and progress. |

---

## 4. Advanced: Multi-file Labs

Drifting Feynman supports complex engineering projects spanning multiple files.

### For Authors:
- **Automatic Compilation**: The system automatically compiles all `.cpp` files in a lab directory.
- **Reference Management**: Any file named `reference_*.cpp` will be ignored during student grading but included for author verification.
- **Custom Builds**: If you need complex linking (e.g., `-lpthread`), create a `Makefile` inside the lab directory. The global grader will automatically use it.

### For Students:
- **Separation of Concerns**: You can create header files (`.h`) and implementation files (`.cpp`) to organize your logic.
- **Transparent Build**: Just run `make grade`. The system handles the multi-file compilation for you, ensuring all your source files are linked correctly.
