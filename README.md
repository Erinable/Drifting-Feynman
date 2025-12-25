# 🌊 Drifting Feynman (C++ 学习实验平台)

![Build Status](https://github.com/REPLACE_WITH_USER/REPLACE_WITH_REPO/actions/workflows/ci.yml/badge.svg)

**Drifting Feynman** 是一个基于 C++ 的游戏化学习系统。它通过一个由大纲驱动的蓝图（Syllabus as Law），自动生成和同步实验内容、知识图谱与等级进度。

## 🚀 快速开始

**第一步 (First Step)**: `make setup` (自动检查并引导安装系统依赖工具)。

### 为学生 (Student)
1. **查看计划**: `make list` (查看课程路线图)。
2. **开启挑战**: `make start lab=lab01_basics`。
3. **验证结果**: `make grade`。
4. **查看成就**: `make profile`。

### 为作者 (Author)
1. **策划大纲**: 编辑 `syllabus.md`。
2. **导入蓝图**: `make ingest`。
3. **物化实验**: `make rebuild`。

---

## 📖 详细文档

更多深入信息请参阅：

### 🏛️ [系统架构 (ARCHITECTURE.md)](docs/ARCHITECTURE.md)
了解项目的“蓝图优先”设计哲学、模块化边界（Metadata, Grader, UI, Authoring）以及底层的 JSON 数据模型。

### 📘 [功能手册 (FUNCTIONAL_GUIDE.md)](docs/FUNCTIONAL_GUIDE.md)
提供完整的指令对照表和详细的操作流程指南，涵盖从学生通关实验到作者发布课程的所有步骤。

### 📜 [大纲编写指南 (SYLLABUS_GUIDE.md)](docs/SYLLABUS_GUIDE.md)
成为顶级的 C++ 课程作者。了解如何通过 Markdown 高效配置实验、声明依赖并开启高阶安全监测。

### 🧠 [设计哲学 (PHILOSOPHY.md)](docs/PHILOSOPHY.md)
深入了解 “Syllabus Sovereignty” (大纲主权) 的核心愿景，以及 Drifting Feynman 如何打造数字课程工厂。

---
*Inspired by the Feynman learning technique and modern gamification.*
*愿你在 C++ 的海洋中，做那个不沉的费曼。*
