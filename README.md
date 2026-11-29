# Chicago Health Risk Navigator - Demo Version

Public demonstration of the Chicago Health Risk Navigator by Sage Analytics & Insights.

It shows broad prevention action categories (Act First, Plan Next, Monitor, Maintain) and
broad need themes for City of Chicago census tracts, plus community-level priority areas.

This demo intentionally contains no exact scores, model drivers, feature weights, model
explanations, or scoring code. Those are available only in the protected version.

Run locally:

```bash
pip install -r requirements.txt
streamlit run app.py
```

Data sources: U.S. Census ACS, CDC PLACES, USDA Food Access Research Atlas, City of Chicago
Data Portal, TIGER/Line 2022 tract boundaries. Generated from the private Sage repository.
