# 📜 Drifting Feynman: 大纲编写指南 (Syllabus Authoring Guide)

Drifting Feynman 遵循 **“Syllabus as Code”** 的理念。`syllabus.md` 是整个课程的唯一真理来源，它不仅定义了教学内容，还驱动了底层工程设施（构建系统、测试框架、依赖管理、安全监测）的自动化配置。

---

## 🛠️ 基础结构 (Basic Structure)

一个标准的 `syllabus.md` 由三个层次组成：

### 1. 课程级别 (Course Level)
- **H1 标题**：定义课程名称。
- **正文描述**：H1 之后、第一个 H2 之前的文字将被作为课程简介。

### 2. 章节级别 (Area/Chapter Level)
- **H2 标题**：定义知识领域或章节名称。章节下的所有实验将自动归类到该领域。

### 3. 实验级别 (Lab Level)
- **列表项 `[lab_id] 标题`**：定义唯一的实验 ID 和展示名称。
    - `- Goal:`：实验的教学目标。
    - `- Tags:`：搜索标签，逗号分隔。关键标签如 `benchmark` 会触发自动配置。
    - `- XP:`：完成后的奖励经验值。
    - `- Difficulty:`：难度级别 (1-10)。
    - `- Prereqs:`：前置实验 ID，逗号分隔。

---

## 🚀 高阶工程配置 (Advanced Config)

通过 `- Config:` 字段，你可以精确控制每个实验的运行时环境。

| 参数名 | 示例值 | 作用描述 |
| :--- | :--- | :--- |
| **`tsan`** | `true` | **Thread Sanitizer**: 开启线程安全监测，捕捉 Data Race (并发课必备)。 |
| **`asan`** | `true` | **Address Sanitizer**: 开启内存安全监测，捕捉溢出与泄露 (内存管理课必备)。 |
| **`test`** | `benchmark` | **测试类型**: 手动指定测试框架 (`gtest`, `benchmark`, `stdio`, `pytest`)。 |
| **`iterations`** | `50` | **基准测试迭代次数**: 仅在 `test=benchmark` 或包含 `benchmark` 标签时生效。 |
| **`max_time_ms`** | `100` | **性能阈值**: 实验通过的最大允许时长（毫秒）。 |
| **`cuda`** | `true` | **CUDA 支持**: 自动开启 NVCC 编译并使用 `.cu` 源文件。 |
| **`simd`** | `avx2` | **SIMD 指令集**: 自动注入指令集标志（支持 `avx2`, `neon`, `avx512`）。 |
| **`prof`** | `cache-misses` | **硬件计数器分析**: 使用 `perf` 采集硬件指标（支持 `cache-misses`, `instructions` 等）。 |
| **`trace`** | `true` | **并发轨迹追踪**: 启用 Chrome Tracing 数据导出并自动部署 `trace.h` 辅助头文件。 |

**示例：**
```markdown
- [lab_05_concurrency] 并发冲突实战
  - Tags: threading, safety
  - Config: tsan=true, iterations=10
```

---

## 📦 依赖管理 (Dependencies)

使用 `- Dependencies:` 字段自动声明外部库。系统会在实验创建时自动生成 `vcpkg.json` 并配置 CMake。

- **格式**：`- Dependencies: 库名1, 库名2`
- **支持**：所有 `vcpkg` 仓库中的库（如 `eigen3`, `fmt`, `nlohmann-json`, `opencv`）。

**示例：**
```markdown
- [lab_08_ml] 神经网络基础
  - Dependencies: eigen3, nlohmann-json
```

---

## 🏎️ 高性能与异构计算 (HPC & Heterogeneous)

Drifting Feynman 提供了对底层硬件的深度支持：

- **CUDA 开发**：
    - 只需要在 Config 中设置 `cuda=true`。
    - 系统会自动将 `src/solution.cpp` 替换为 `src/solution.cu`，并在 CMake 中调用 `enable_language(CUDA)`。
- **SIMD 优化**：
    - 使用 `simd=avx2` 等参数，系统会自动在编译器标志中注入 `-mavx2` 或 `-mfpu=neon`，确保你的向量化代码能正确编译。
- **性能剖析**：
    - 使用 `prof=cache-misses`，`make grade` 会自动调用 `perf stat` (Linux) 并展示硬件级别的效率报告。
- **可视化辅助**：
    - **C++ Insights**: 学生可用 `make insight lab=xxx` 查看模板展开后的源码。
    - **Concurrency Tracing**: 设置 `trace=true` 后，实验目录下将自动获得 `include/drifting_feynman/trace.h`。学生可以使用 `DF_TRACE_EVENT` 宏记录事件，并通过 `make grade TRACE=1` 生成可供 `chrome://tracing` 查看的轨迹文件。
- **启发式 Tips**：
    - 系统会根据错误类型（如模板编译失败或并发实验未通过）自动弹出针对性的操作建议。

---

## 📝 PLT 工具链集成 (PLT Scaffolding)

当实验涉及编译器开发时，你可以直接在 Tags 中标注。CMake 模板已内置以下支持：

- **Tags**: 包含 `flex`, `bison` 时，构建系统会自动寻找对应的工具链。
- **文件支持**：系统会预置对 `.l` (Flex) 和 `.y` (Bison) 文件的编译逻辑支持。

---

## 🔄 生产工作流 (Workflow)

编写完大纲后，请使用以下标准命令同步你的教学工厂：

1. **`make setup`**：一键检查并引导安装缺少的系统工具（如 CMake, Flex, Bison, C++ Insights 等）。
2. **`make ingest`**：将 Markdown 大纲吸收到系统元数据 (`curriculum.json`)。
2. **`make sync`**：将最新配置（如新的 Config 或 Dependencies）同步到已存在的实验 JSON 中。
3. **`make rebuild`**：自动创建大纲中新增的、且物理磁盘上尚不存在的实验目录结构。

---
**提示：大纲就是你的代码。让 Drifting Feynman 处理剩下的繁重工程工作！**
