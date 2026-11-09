PYTHON := $(CURDIR)/.venv/bin/python

.PHONY: demo check clean

demo:
	$(PYTHON) scripts/demo.py

check:
	$(PYTHON) -m pytest tests/ -v -p no:cacheprovider

clean:
	rm -rf -- runs/
