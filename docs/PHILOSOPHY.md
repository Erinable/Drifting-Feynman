# Project Philosophy: The "Course Factory"

Drifting Feynman has evolved from a simple lab grader into a sophisticated, engine-driven **Curriculum Factory**. The system is built on several key engineering and pedagogical pillars:

## 1. Syllabus Sovereignty (大纲主权)
The `syllabus.md` is the ultimate Source of Truth. It is not just documentation; it is **executable intent**. The ingestion engine (`make ingest`) and materialization pipeline (`make rebuild`) ensure that the physical workspace always reflects the author's latest pedagogical draft. This "What You Write Is What You Get" approach minimizes the cognitive load of course maintenance.

## 2. Integrated Developer Experience (DX)
The system serves two distinct masters with equal precision:
- **For Students**: A gamified, safe environment with XP rewards, Level progression, and built-in memory safety checks (ASan). It turns C++ learning into an interactive "quest."
- **For Authors**: A robust toolchain featuring `make lint` for quality enforcement, `make sync` for metadata alignment, and `make reset` for safe project re-initialization.

## 3. High-Fidelity Engineering
Beyond basic algorithms, the system supports real-world C++ engineering practices. Through automatic globbing and optional Makefile overrides, it handles complex scenarios like multi-file modularization and external linking.

## 4. The Production Loop
The curriculum lifecycle is now fully closed:
**Creative Draft (`syllabus.md`) → Blueprint Ingestion → Physical Scaffolding → Quality Audit (`lint`) → Branded Distribution (`dist`)**.

---
*Drifting Feynman: Turning pedagogical vision into standardized, production-ready curriculum.*
