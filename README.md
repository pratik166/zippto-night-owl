# Zippto Night Owl: are night orders worth it?

**Answer:** not as run today. Night orders lose Rs 21.52 each. End free night delivery, close nights in Gurugram and Hyderabad, keep Bengaluru, give Mumbai 8 weeks.

- Report: `report/Zippto_Night_Owl_report.pdf` (CFO memo: `report/CFO_memo.pdf`)
- Dashboard: https://zippto-night-owl-ypaoa6adjnlccm5mjoqz36.streamlit.app/
- SQL: `sql/`; statistics: `experiment.py`; independent check: `verify.py`

## Reproduce
    pip install -r requirements.txt
    python run.py          # builds zippto.db, outputs/, data/dashboard.csv.gz
    python experiment.py
    python verify.py
    python make_report.py
    streamlit run app.py

## Deploy the dashboard
On share.streamlit.io, sign in with GitHub, create an app from this repo, main file `app.py`.
