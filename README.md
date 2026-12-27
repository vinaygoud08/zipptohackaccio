# Zippto Night Owl

Run from this directory with Python 3.12.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## GitHub and Streamlit Community Cloud

1. Extract the ZIP. Commit app.py, model.py, requirements.txt, .streamlit and data together at the repository root. Keep the data private unless the event permits redistribution. The bundled orders.csv.gz is a lossless copy of orders.csv.
2. In Streamlit Community Cloud choose Create app, select the repository and branch, set app.py as the entry point and choose Python 3.12. Deploy. Keep app access restricted if needed. Anyone with app access can export order data.
3. Replace the files in data and commit to update the repository source. After deployment updates, reopen the app or click Reload data under Connect data. No GitHub token or raw URL is needed. An uncompressed orders.csv takes priority over orders.csv.gz. Keep just one version.
4. For temporary analysis select Upload files and supply all seven data files together. This does not write back to GitHub. Content changes trigger fresh calculations. Use the bundled column names, types, unique dimension IDs, status values and cost keys. The launch date lives in model.py. Change it for a different campaign.

## Using the report

Open the sidebar to navigate. Blank city or store filters include all. Dates are inclusive in IST. Overview defaults to launch onward. Hover for detail, zoom or use the Plotly camera icon. Data & export provides filtered clean CSV output. This output has no refund rows and should not replace raw orders. Answer table provides full-scope results with Python queries. See data/questions.md and data/README.md.

## Accounting and scope

The model counts UTC markers before deduplication, keeps the first copy of each transaction ID, excludes tests, and links refund amounts to the original delivery. Unmarked times are IST and Z or +00:00 means UTC. Each store ID determines city. Night covers 00:00 through 03:59 IST. The observation window runs from the first to last delivered date. The supplied data has no pre-launch night deliveries.

Net GMV deducts refund value. The cost sheet defines revenue independently as gross margin times discounted GMV plus fee. CM deducts packaging, hourly rider cost and all enabled store-nights in the reporting window from launch, including idle nights. A zero-order group can have a loss and undefined per-order margin. The simulator holds volume and other costs constant.

Repeat and experiment pages count only post-launch night orders. A city selection on the experiment page limits both order city and customer home city. A store selection limits orders only. Error bars are approximate group mean intervals, not a significance test for lift. The experiment measures free delivery, not the causal impact of launching nights. Repeat while incentives run does not establish a lasting habit.

## Verification

Run python check.py for baseline calculations and python test_app.py for Streamlit page and filter smoke tests on the supplied dataset. Revisit dataset-specific checks if replacing the sample.
