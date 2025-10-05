# update_data.py
import requests, pandas as pd

# --------- Adjustable settings ----------
QUERY      = "space biology OR microgravity OR spaceflight OR NASA OR GeneLab OR OSDR"
FROM_DATE  = "2008-01-01"   # change to taste
PER_PAGE   = 200            # max
USE_CURSOR = True           # recommended
MAILTO     = "you@example.com"  # optional, improves rate limiting
# ---------------------------------------

BASE = "https://api.openalex.org/works"

def pages():
    if USE_CURSOR:
        cursor = "*"
        while True:
            params = {
                "search": QUERY,
                "filter": f"type:journal-article,language:en,from_publication_date:{FROM_DATE}",
                "per-page": PER_PAGE,
                "cursor": cursor,
                "mailto": MAILTO,
            }
            r = requests.get(BASE, params=params, timeout=60)
            r.raise_for_status()
            js = r.json()
            results = js.get("results", [])
            if not results:
                break
            yield results
            cursor = js.get("meta", {}).get("next_cursor")
            if not cursor:
                break
    else:
        page = 1
        while True:
            params = {
                "search": QUERY,
                "filter": f"type:journal-article,language:en,from_publication_date:{FROM_DATE}",
                "per-page": PER_PAGE,
                "page": page,
                "mailto": MAILTO,
            }
            r = requests.get(BASE, params=params, timeout=60)
            r.raise_for_status()
            js = r.json()
            results = js.get("results", [])
            if not results:
                break
            yield results
            page += 1

def reconstruct_abstract(work: dict) -> str:
    inv = work.get("abstract_inverted_index")
    if isinstance(inv, dict) and inv:
        word_pos = [(pos, w) for w, poss in inv.items() for pos in poss]
        word_pos.sort(key=lambda t: t[0])
        text = " ".join(w for _, w in word_pos)
        return text[:500]
    return (work.get("abstract") or "")[:500]

def normalize(batch):
    rows = []
    for w in batch:
        title   = w.get("title") or ""
        year    = w.get("publication_year") or None
        summary = reconstruct_abstract(w)
        rows.append({
            "paper": title,
            "organism": "",
            "condition": "",
            "result": "",
            "summary": summary,
            "year": year
        })
    return rows

def main():
    all_rows = []
    for result_page in pages():
        all_rows += normalize(result_page)

    df = pd.DataFrame(all_rows)
    if not df.empty:
        df = df.drop_duplicates(subset=["paper", "year"]).reset_index(drop=True)

    # Merge with existing data (keep manual rows)
    try:
        old = pd.read_csv("data.csv")
        merged = pd.concat([old, df], ignore_index=True)\
                   .drop_duplicates(subset=["paper", "year"])
    except FileNotFoundError:
        merged = df

    merged.to_csv("data.csv", index=False, encoding="utf-8")
    print(f"Saved {len(merged)} rows to data.csv")

if __name__ == "__main__":
    main()
