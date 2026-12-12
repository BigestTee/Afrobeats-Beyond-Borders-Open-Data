# Afrobeats Beyond Borders

BigestTee’s Afrobeats music intelligence portfolio. The application brings together 30 artist catalogues, submitted ListenBrainz activity, English Wikipedia readership, documented performances, World Bank market indicators and individually attributed commercial evidence.

## Run the application

Use Python 3.12. From the repository root, install the pinned dependencies and launch Streamlit.

```text
python -m pip install -r requirements.txt
python -m streamlit run full_v2/app.py
```

For Community Cloud use app file `full_v2/app.py`, branch `main` and Python 3.12. Data and credited images are bundled. Plotly can retrieve standard basemap outlines from its CDN. The application does not need the original workstation or any account secrets.

## Data and image credits

See [Data Sources, Licences & Attribution](source_and_licence_register.csv), the [image credits](licensed_image_inventory.csv), the [archive coverage](history_export_coverage.csv) and [field inventory](data_dictionary.csv). The commercial records are attributed factual summaries with direct source links. There is no third-party publication licence implied for linked source pages. Album artwork uses typographic cards where a reuse licence has not been established.

ListenBrainz measures submitted listens by participating accounts. The exported windows contain backfills and partial historical coverage. World Bank data describe economies, concert records describe performance locations, and Wikipedia counts page requests. The application keeps those measures distinct.

## Verification

Run `python verify_full_v2.py` after installing dependencies. See the [validation report](FINAL_VALIDATION.md), [12-dashboard comparison](dashboard_comparison.md) and [file checksums](release_file_inventory.csv).
