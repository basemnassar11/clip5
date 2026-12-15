PREFIX ?= $(HOME)/.local

.PHONY: typecheck hooks lint install install-autostart install-shortcut install-all uninstall purge test check canary

install:
	PREFIX="$(PREFIX)" ./install.sh

install-autostart:
	PREFIX="$(PREFIX)" ./install.sh --autostart

install-shortcut:
	PREFIX="$(PREFIX)" ./install.sh --shortcut

install-all:
	PREFIX="$(PREFIX)" ./install.sh --autostart --shortcut

uninstall:
	PREFIX="$(PREFIX)" ./uninstall.sh

purge:
	PREFIX="$(PREFIX)" ./uninstall.sh --purge

test:
	python3 -m pytest -q

typecheck:
	scripts/typecheck.sh

check:
	bash scripts/check-env.sh

canary:
	python3 scripts/probe_clipboard.py

hooks:
	git config core.hooksPath .githooks

lint:
	ruff check .
