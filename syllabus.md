# 现代 C++ 工业级开发 (Modern C++ Industrial Engineering)

本课程深入实践现代 C++ 在高性能计算、并发编程和编译器设计中的应用。所有实验均自动化生成，支持全量静态分析与运行时安全监测。

## 模块化与工程基础 (Engineering Foundations)

- [lab01_math_lib] 基础 CMake 与 GTest
  - Goal: 学习多文件 CMake 项目结构与 Google Test 基础。
  - Tags: cmake, gtest, basic
  - XP: 200
  - Difficulty: 3

## 并发编程安全 (Concurrency Safety)

- [lab02_atomic_race] 原子操作与数据竞争
  - Goal: 编写一个存在竞态冲突的代码，并使用 Thread Sanitizer 捕捉它。
  - Tags: threading, tsan, safety
  - Config: tsan=true
  - XP: 400
  - Difficulty: 6

- [lab03_singleton] 线程安全单例
  - Goal: 实现 std::call_once 驱动的线程安全单例。
  - Prereqs: lab02_atomic_race
  - Tags: patterns, thread_safe, tsan
  - Config: tsan=true
  - XP: 400
  - Difficulty: 7

## 编译器开发 (PLT Tooling)

- [lab04_mini_lexer] 词法分析器基础
  - Goal: 使用 Flex 生成一个基础的词法扫描器，并集成到 CMake 构建流中。
  - Tags: plt, flex, compilers
  - XP: 500
  - Difficulty: 7

## 高性能计算与模型系统 (High Performance / MLSys)

- [lab05_fast_linalg] 高性能线性代数 (vcpkg)
  - Goal: 使用 Eigen 库实现矩阵乘法，并通过基准测试验证性能。
  - Tags: mlsys, vcpkg, eigen, benchmark
  - Dependencies: eigen3
  - Config: iterations=50, max_time_ms=50
  - XP: 600
  - Difficulty: 8

## 硬件加速与异构计算 (Hardware Acceleration)

- [lab06_simd_avx2] SIMD 向量化 (AVX2)
  - Goal: 使用 AVX2 指令集手动优化浮点数组求和。
  - Tags: simd, optimization, benchmark
  - Config: simd=avx2, iterations=100, max_time_ms=10
  - XP: 500
  - Difficulty: 7

- [lab07_cuda_basic] CUDA 编程基础
  - Goal: 编写第一个 CUDA Kernel 实现向量加法。
  - Tags: cuda, gpu, heterogeneous
  - Config: cuda=true
  - XP: 700
  - Difficulty: 8

- [lab08_perf_counters] 硬件计数器分析
  - Goal: 分析缓存不友好代码的 Cache Misses。
  - Tags: performance, profiling
  - Config: prof=cache-misses, test=benchmark, iterations=5
  - XP: 600
  - Difficulty: 8

## 极致教学体验 (Educational Visualization)

- [lab09_template_magic] 模板元编程初步
  - Goal: 使用模板递归实现编译期阶乘计算。
  - Tags: template, metaprogramming
  - XP: 400
  - Difficulty: 6

- [lab10_trace_race] 并发轨迹分析
  - Goal: 使用 Chrome Tracing 分析数据竞争与锁争用。
  - Tags: threading, concurrency, trace
  - Config: trace=true
  - XP: 500
  - Difficulty: 7
