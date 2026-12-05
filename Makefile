PY ?= python3

.PHONY: help doctor sample demo mcp test lint clean

help:
	@echo "doctor  环境自检"
	@echo "sample  生成合成样片库"
	@echo "demo    跑完整策展流水线"
	@echo "mcp     以 MCP server 启动"
	@echo "test    运行测试"
	@echo "clean   清理产物"

doctor:
	$(PY) -m curator doctor

sample:
	$(PY) scripts/make_sample_library.py --out var/library --count 60

demo:
	$(PY) -m curator demo --library var/library

mcp:
	$(PY) -m curator mcp

test:
	$(PY) -m unittest discover -s tests -v

lint:
	$(PY) -m compileall -q curator tests scripts

clean:
	rm -rf var out __pycache__ .pytest_cache
	find . -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
