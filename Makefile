.DEFAULT_GOAL := help
.PHONY: help deploy deploy-check connector-status prepare-github prepare-connectors

help:
	@echo 'make deploy           Verify and deploy signed connector releases'
	@echo 'make deploy-check     Check signed releases and live targets without applying'
	@echo 'make connector-status Verify a read on each installed release or recover its ticket'
	@echo 'make prepare-github   Prepare a private review for the public monorepo commit'
	@echo 'make prepare-connectors INPUTS=/private/directory'

deploy deploy-check connector-status prepare-github:
	@bash scripts/deploy-connectors.sh "$@"

prepare-connectors:
	@test -n "$$INPUTS" || { echo "Set INPUTS to a private directory"; exit 2; }
	@python3 -I -B scripts/connector_prepare.py --inputs "$$INPUTS"
