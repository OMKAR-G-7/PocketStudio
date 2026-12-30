.PHONY: test check release
test:
	PYTHONPATH=src python -m unittest discover -s tests -v
check:
	python -m compileall -q src scripts tests
	python -m ruff check src scripts tests
	$(MAKE) test
release:
	python scripts/release.py
	python -m build
