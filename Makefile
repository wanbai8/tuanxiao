.PHONY: init dev docker-up server-dev admin-dev mini-install mini-dev mini-build

init:
	npm run init

dev:
	npm run dev

docker-up:
	npm run docker:up

server-dev:
	npm run server:dev

admin-dev:
	npm run admin:dev

mini-install:
	npm run mini:install

mini-dev:
	npm run mini:dev

mini-build:
	npm run mini:build
