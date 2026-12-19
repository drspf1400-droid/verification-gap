.PHONY: all corpus experiment guarded analyze figures second test clean

all: corpus experiment guarded analyze figures second

corpus:
	python3 corpus/generate.py

experiment:
	python3 src/run_experiment.py --repeats 3

guarded:
	python3 src/run_guarded.py

analyze:
	python3 src/analyze.py

figures:
	python3 src/make_figure.py

second:
	cd second-target && python3 generate.py && python3 run.py

test:
	python3 -m pytest -q tests

clean:
	rm -rf corpus_out results/guarded.csv __pycache__ src/__pycache__
