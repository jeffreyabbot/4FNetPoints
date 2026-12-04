Future Weekly Workflow (Whenever you scrape new games)
Run your scrapers as usual (creating .xlsx files).
Run python convert_to_parquet.py (takes ~1 second).
Delete game_index.json, run python -m streamlit run App.py for 3 seconds so it rebuilds game_index.json.
Run git add . 
→
→
 git commit -m "Add round X" 
→
→
 git pushy
 