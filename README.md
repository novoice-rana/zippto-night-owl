# Zippto Night Owl: are late-night orders making or losing money?

**Answer:** they lose money today (-21.52 rupees per night order against +97.17 by day).
See the report for the decision.

- Dashboard: (add your Streamlit link here)
- Report and CFO memo: `report.pdf`

## Files
- `sql/01_clean.sql` cleaning and cost build-up
- `sql/02_questions.sql` the 12 questions
- `sql/03_unit_economics.sql` margin by hour band, city, store
- `run.py` rebuilds clean data and prints the answers
- `experiment.py` experiment tests, scenarios, bonus analysis
- `app.py` Streamlit dashboard

## Reproduce
1. Download the dataset from https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip and unzip it into `data/`.
2. `pip install -r requirements.txt`
3. `python run.py`, then `python experiment.py`
4. `streamlit run app.py`

Built with help from AI (Claude); see "AI judgment" in the report.
