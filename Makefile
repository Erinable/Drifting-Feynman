CXX = clang++
CXXFLAGS = -std=c++17 -Wall -Wextra -Wpedantic

# AddressSanitizer support (use ASAN=1 to enable)
ifeq ($(ASAN), 1)
	CXXFLAGS += -fsanitize=address -g
	ASAN_FLAG = --asan
endif

# ThreadSanitizer support (use TSAN=1 to enable)
ifeq ($(TSAN), 1)
	CXXFLAGS += -fsanitize=thread -g
	TSAN_FLAG = --tsan
endif

# Tracing support (use TRACE=1 to enable)
ifeq ($(TRACE), 1)
	TRACE_FLAG = --trace
endif

PYTHON = python3
CLI = $(PYTHON) df.py

# Discover all labs in the labs/ directory
LABS = $(wildcard labs/*)
LAB_NAMES = $(notdir $(LABS))

.PHONY: all clean grade test help start setup format profile search next browse lint create sync roadmap rebuild publish dist clean-dist reset ingest $(LAB_NAMES)

# Build hello.cpp and all labs
all: hello $(LAB_NAMES)

hello: hello.cpp
	$(CXX) $(CXXFLAGS) -o hello hello.cpp

# Pattern rule for labs
$(LAB_NAMES): %: labs/%/solution.cpp
	$(CXX) $(CXXFLAGS) -o labs/$@/solution labs/$@/solution.cpp

# ==========================================
# Student commands: proxy to CLI
# ==========================================

grade:
	@$(CLI) grade $(if $(lab),$(lab),all) $(ASAN_FLAG) $(TSAN_FLAG) $(TRACE_FLAG)

test:
	@$(CLI) test $(if $(lab),$(lab),all) $(ASAN_FLAG) $(TSAN_FLAG) $(TRACE_FLAG)

help:
	@$(CLI) help $(if $(lab),$(lab),all)

list:
	@$(CLI) list $(if $(lab),$(lab),all) $(if $(chapter),--chapter "$(chapter)",)

start:
	@$(CLI) start $(lab)

setup:
	@$(CLI) setup

format:
	@$(CLI) format $(if $(lab),$(lab),all)

profile:
	@$(CLI) profile

search:
	@$(CLI) search $(query)

next:
	@$(CLI) next

browse:
	@$(CLI) browse

insight:
	@$(CLI) insight $(lab)

# ==========================================
# Author commands: proxy to CLI
# ==========================================

create:
	@$(CLI) create $(lab) $(if $(builder),--builder $(builder),)

sync:
	@$(CLI) sync $(if $(purge),--purge,)

lint:
	@$(CLI) lint $(if $(lab),$(lab),all)

roadmap:
	@$(CLI) roadmap

ingest:
	@$(CLI) ingest $(if $(source),$(source),all)

rebuild:
	@$(CLI) rebuild

publish:
	@$(CLI) publish $(lab)

dist:
	@$(CLI) dist

clean-dist:
	rm -rf dist

reset:
	@$(CLI) reset

# ==========================================
# Utilities
# ==========================================

clean:
	rm -f hello
	find labs -name "solution" -type f -delete
	rm -rf .cache
#   Note: Use 'make reset' to purge all labs, metadata, and progress.
