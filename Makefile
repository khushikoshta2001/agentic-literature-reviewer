PY ?= python
TOPIC ?= time-aware graph retrieval-augmented generation for multi-hop news question answering

.PHONY: test smoke review evaluate report clean
test:
	$(PY) -m pytest tests -q
smoke:
	$(PY) run.py --smoke --ablations
review:
	$(PY) run.py --topic "$(TOPIC)"
ablations:
	$(PY) run.py --topic "$(TOPIC)" --ablations
evaluate:
	$(PY) run.py --stage evaluate
report:
	$(PY) run.py --stage report
clean:
	rm -rf runs cache
