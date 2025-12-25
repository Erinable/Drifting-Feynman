# Architecture Deep Dive

Drifting Feynman is built as a **Sovereign Curriculum System**, where a central pedagogical blueprint (the Syllabus) drives the entire physical workspace and student experience.

## 1. Design Philosophy: "The Syllabus is Law"

The project adheres to an **Irreconcilable Blueprint Hierarchy**:
1. **Syllabus (`syllabus.md`)**: The human-readable intent.
2. **Roadmap (`curriculum.json`)**: The machine-readable blueprint.
3. **Knowledge Graph (`knowledge.json`)**: The thematic index.
4. **Physical Labs (`labs/`)**: The concrete implementations.

This ensure that editing a single Markdown file can trigger a cascaded update of the entire ecosystem, from directory structures to gamification metrics.

## 2. Module Responsibilities

The system is modularized into specialized cores:

| Module | Role | Core Responsibilities |
| :--- | :--- | :--- |
| **`df.py`** | **The Dispatcher** | Entry point, CLI argument parsing, command routing, and help system. |
| **`src/core/metadata.py`** | **The Brain** | Data loading, gamification (XP/Level) calculations, and progress tracking. |
| **`src/core/grader.py`** | **The Judge** | Lab compilation, test execution, ASan integration, and feedback generation. |
| **`src/core/authoring.py`** | **The Factory** | Syllabus parsing, curriculum ingestion, lab scaffolding, and sync logic. |
| **`src/core/ui.py`** | **The Face** | Terminal aesthetics, dynamic table rendering, and Unicode-aware alignment. |

## 3. Data Model

### `curriculum.json` (The Blueprint)
Contains the formal `course_title`, `course_description`, and the definitive list of labs (order, difficulty, XP, prerequisites). This file dictates what `make list` and the distributed manual display.

### `knowledge.json` (The Thematic Graph)
Groups topics into Knowledge Areas. Inherits `course_title` and `course_description` to maintain thematic consistency. It decouples pedagogical order from knowledge structure.

### `.progress.json` (State Persistence)
Stores student achievements, including completed lab IDs and current experience status. Locked to the local workspace.

## 4. Key Workflows

- **Student Workflow**: `list` → `start` → `code` → `grade`.
- **Authoring Pipeline**: `ingest` (Syllabus → JSON) → `rebuild` (JSON → Folders) → `sync` (Consistency check).
- **Distribution**: `dist` command dynamically generates a branded `README.md` and packages a purified student release by stripping authoring logic and solution secrets.

## 5. Multi-file & Custom Build Logic

The system is designed to support both simple single-file experiments and complex multi-file engineering projects:

1. **Automatic Globbing**: By default, `src/core/grader.py` discovers all `.cpp` files in a lab directory. It automatically excludes `reference_*.cpp` files during student grading, ensuring all legitimate solution components are compiled together.
2. **Makefile Override**: If a lab directory contains a local `Makefile`, the grader will delegate the build process to it. This allows for advanced scenarios involving external libraries or custom compiler flags.
3. **Internal Hierarchy**: Header files (`.h`/`.hpp`) should be placed alongside source files; they are automatically managed by the C++ preprocessor once included.
