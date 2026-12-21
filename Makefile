PORT ?= 8000
RUN = uv run --python 3.12 --with-requirements requirements.txt
DEV = $(RUN) --with-requirements requirements-dev.txt --with-requirements requirements-agent.txt

.PHONY: check format setup test build preview

check:
	$(RUN) python scripts/format_papers.py --check
	$(RUN) python scripts/schema.py --check
	$(RUN) python scripts/build.py --check-data
	$(RUN) python scripts/build.py --check-repo

format:
	$(RUN) python scripts/format_papers.py --write

setup:
	$(DEV) python -m playwright install --only-shell chromium

test: build
	@for file in site/identity.js site/query.js site/views.js site/app.js scripts/query.cjs; do node --check "$$file" || exit 1; done
	node --test tests/home.test.cjs
	$(DEV) python -m pytest -q

build:
	$(RUN) python scripts/build.py --out dist

preview: build
	$(RUN) python -m http.server $(PORT) --bind 127.0.0.1 --directory dist
