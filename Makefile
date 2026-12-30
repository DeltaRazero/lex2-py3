
# Check the interpreter that will run the tests.
ifeq ($(shell python -c "from importlib.util import find_spec; print(bool(find_spec('pytest')))"),True)
    TEST_FRAMEWORK = python -m pytest
endif
TEST_FRAMEWORK ?= python -m unittest discover -s

# *****************************************************************************

.PHONY: all build install test upload docs
all: build install

build:
	# Clean dist folder (if it exists)
	find ./ -type d -name "dist" -exec rm -r {} \; -prune

	# Create source archive and wheel
	python setup.py sdist bdist_wheel

	# Clean after building
	python setup.py clean --all
	find ./ -type d -name "*.egg-info" -exec rm -r {} \; -prune

test:
	$(TEST_FRAMEWORK) tests

install:
	python setup.py install

docs:
	cd docs && $(MAKE)

upload:
	python -m twine upload dist/*
