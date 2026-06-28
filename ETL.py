import re 
import json 

def extract_json_dict(text_or_msg) -> dict:
    # If you accidentally pass an AIMessage, use .content
    s = getattr(text_or_msg, "content", text_or_msg)
    if not isinstance(s, str):
        raise TypeError(f"Expected str or message with .content, got {type(text_or_msg)}")

    s = s.strip()

    # Remove common wrappers
    s = re.sub(r"^</think>\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"(?:json)?\s*", "", s, flags=re.IGNORECASE)
    s = s.replace("", "").strip()

    # IMPORTANT: DeepSeek sometimes outputs Python literals inside the JSON-looking dict
    # Convert them to JSON equivalents
    s = re.sub(r"\bNone\b", "null", s)
    s = re.sub(r"\bTrue\b", "true", s)
    s = re.sub(r"\bFalse\b", "false", s)

    decoder = json.JSONDecoder()

    # Scan for the first JSON object starting at any "{"
    for m in re.finditer(r"\{", s):
        try:
            obj, _ = decoder.raw_decode(s[m.start():])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue

    raise ValueError("No valid JSON dictionary found in model output.")

if __name__ == "__main__":
    resp_string = """  The user wants to find street candidates for the query: "along hwy 99 between mcconnell state recreation area and vincent pogwitz memorial".

1.  **Analyze User Query:**
    *   **Highway:** "hwy 99"
    *   **Start Location:** "mcconnell state recreation area"
    *   **End Location:** "vincent pogwitz memorial"
    *   **Keywords:** along, hwy, 99, between, mcconnell, state, recreation, area, vincent, pogwitz, memorial, march, 2025.

2.  **Analyze Candidates & Keyword Matching:**
    *   **Rule:** "Return indices only if there is an **exact match of atleast one keyword** from the user query and the street names in the candidates list."

    *   **Start Street Candidates:**
        *   0: `RTE 99 S/O CECIL AVE NB` - Contains "99". Matches keyword "99".
        *   1: `RTE 99 S/O CECIL AVE SB` - Contains "99". Matches keyword "99".
        *   2-4: `Mack Rd at 99SB` - Contains "99" (substring/token). Matches "99".
        *   5-7: `Off to Mitchell Rd`, `Off to SR 59/J St` - No shared keywords.
        *   8-9: `Mokelumne River` - No shared keywords.

    *   **End Street Candidates:**
        *   0-3, 9: `Victor Rd`, `Off to...` - No shared keywords.
        *   4: `Hunter Rd` - No shared keywords.
        *   5-8: `...Winton Pkwy` - No shared keywords.

3.  **Evaluate "Best Matching":**
    *   **Geography/Semantics:**
        *   "McConnell State Recreation Area" is located near the Merced River in Delhi, CA (Merced County).
        *   "Vincent Pogwitz Memorial" is located on Highway 99 near Winton Parkway in Atwater, CA (Merced County).
        *   The correct geographic segment is roughly from Delhi/Merced to Atwater.
        *   Candidate `Off to SR 59/J St` (Start #7) is in Merced.
        *   Candidate `Winton Pkwy` (End #5-8) is in Atwater and is the location of the memorial.
    *   **Conflict:**
        *   The geographically correct candidates (Start #7, End #5-8) **do not contain any exact keywords** from the user query (e.g., "McConnell", "Vincent", "99", "Memorial").
        *   The candidates that *do* contain a keyword ("99" in Start #0-4) correspond to locations in Delano (Cecil Ave) and Sacramento (Mack Rd), which are 100+ miles away from the requested segment.

4.  **Conclusion:**
    *   The prompt strictly requires an "exact match of atleast one keyword".
    *   The geographically relevant candidates fail this test.

    *   **End Street Candidates:**
        *   0-3, 9: `Victor Rd`, `Off to...` - No shared keywords.
        *   4: `Hunter Rd` - No shared keywords.
        *   5-8: `...Winton Pkwy` - No shared keywords.

3.  **Evaluate "Best Matching":**
    *   **Geography/Semantics:**
        *   "McConnell State Recreation Area" is located near the Merced River in Delhi, CA (Merced County).
        *   "Vincent Pogwitz Memorial" is located on Highway 99 near Winton Parkway in Atwater, CA (Merced County).
        *   The correct geographic segment is roughly from Delhi/Merced to Atwater.
        *   Candidate `Off to SR 59/J St` (Start #7) is in Merced.
        *   Candidate `Winton Pkwy` (End #5-8) is in Atwater and is the location of the memorial.
    *   **Conflict:**
        *   The geographically correct candidates (Start #7, End #5-8) **do not contain any exact keywords** from the user query (e.g., "McConnell", "Vincent", "99", "Memorial").
        *   The candidates that *do* contain a keyword ("99" in Start #0-4) correspond to locations in Delano (Cecil Ave) and Sacramento (Mack Rd), which are 100+ miles away from the requested segment.

4.  **Conclusion:**
    *   The prompt strictly requires an "exact match of atleast one keyword".
    *   The geographically relevant candidates fail this test.
        *   0-3, 9: `Victor Rd`, `Off to...` - No shared keywords.
        *   4: `Hunter Rd` - No shared keywords.
        *   5-8: `...Winton Pkwy` - No shared keywords.

3.  **Evaluate "Best Matching":**
    *   **Geography/Semantics:**
        *   "McConnell State Recreation Area" is located near the Merced River in Delhi, CA (Merced County).
        *   "Vincent Pogwitz Memorial" is located on Highway 99 near Winton Parkway in Atwater, CA (Merced County).
        *   The correct geographic segment is roughly from Delhi/Merced to Atwater.
        *   Candidate `Off to SR 59/J St` (Start #7) is in Merced.
        *   Candidate `Winton Pkwy` (End #5-8) is in Atwater and is the location of the memorial.
    *   **Conflict:**
        *   The geographically correct candidates (Start #7, End #5-8) **do not contain any exact keywords** from the user query (e.g., "McConnell", "Vincent", "99", "Memorial").
        *   The candidates that *do* contain a keyword ("99" in Start #0-4) correspond to locations in Delano (Cecil Ave) and Sacramento (Mack Rd), which are 100+ miles away from the requested segment.

4.  **Conclusion:**
    *   The prompt strictly requires an "exact match of atleast one keyword".
    *   The geographically relevant candidates fail this test.

3.  **Evaluate "Best Matching":**
    *   **Geography/Semantics:**
        *   "McConnell State Recreation Area" is located near the Merced River in Delhi, CA (Merced County).
        *   "Vincent Pogwitz Memorial" is located on Highway 99 near Winton Parkway in Atwater, CA (Merced County).
        *   The correct geographic segment is roughly from Delhi/Merced to Atwater.
        *   Candidate `Off to SR 59/J St` (Start #7) is in Merced.
        *   Candidate `Winton Pkwy` (End #5-8) is in Atwater and is the location of the memorial.
    *   **Conflict:**
        *   The geographically correct candidates (Start #7, End #5-8) **do not contain any exact keywords** from the user query (e.g., "McConnell", "Vincent", "99", "Memorial").
        *   The candidates that *do* contain a keyword ("99" in Start #0-4) correspond to locations in Delano (Cecil Ave) and Sacramento (Mack Rd), which are 100+ miles away from the requested segment.

4.  **Conclusion:**
    *   The prompt strictly requires an "exact match of atleast one keyword".
    *   The geographically relevant candidates fail this test.
        *   "McConnell State Recreation Area" is located near the Merced River in Delhi, CA (Merced County).
        *   "Vincent Pogwitz Memorial" is located on Highway 99 near Winton Parkway in Atwater, CA (Merced County).
        *   The correct geographic segment is roughly from Delhi/Merced to Atwater.
        *   Candidate `Off to SR 59/J St` (Start #7) is in Merced.
        *   Candidate `Winton Pkwy` (End #5-8) is in Atwater and is the location of the memorial.
    *   **Conflict:**
        *   The geographically correct candidates (Start #7, End #5-8) **do not contain any exact keywords** from the user query (e.g., "McConnell", "Vincent", "99", "Memorial").
        *   The candidates that *do* contain a keyword ("99" in Start #0-4) correspond to locations in Delano (Cecil Ave) and Sacramento (Mack Rd), which are 100+ miles away from the requested segment.

4.  **Conclusion:**
    *   The prompt strictly requires an "exact match of atleast one keyword".
    *   The geographically relevant candidates fail this test.
        *   Candidate `Off to SR 59/J St` (Start #7) is in Merced.
        *   Candidate `Winton Pkwy` (End #5-8) is in Atwater and is the location of the memorial.
    *   **Conflict:**
        *   The geographically correct candidates (Start #7, End #5-8) **do not contain any exact keywords** from the user query (e.g., "McConnell", "Vincent", "99", "Memorial").
        *   The candidates that *do* contain a keyword ("99" in Start #0-4) correspond to locations in Delano (Cecil Ave) and Sacramento (Mack Rd), which are 100+ miles away from the requested segment.

4.  **Conclusion:**
    *   The prompt strictly requires an "exact match of atleast one keyword".
    *   The geographically relevant candidates fail this test.
        *   The geographically correct candidates (Start #7, End #5-8) **do not contain any exact keywords** from the user query (e.g., "McConnell", "Vincent", "99", "Memorial").
        *   The candidates that *do* contain a keyword ("99" in Start #0-4) correspond to locations in Delano (Cecil Ave) and Sacramento (Mack Rd), which are 100+ miles away from the requested segment.

4.  **Conclusion:**
    *   The prompt strictly requires an "exact match of atleast one keyword".
    *   The geographically relevant candidates fail this test.
        *   The candidates that *do* contain a keyword ("99" in Start #0-4) correspond to locations in Delano (Cecil Ave) and Sacramento (Mack Rd), which are 100+ miles away from the requested segment.

4.  **Conclusion:**
    *   The prompt strictly requires an "exact match of atleast one keyword".
    *   The geographically relevant candidates fail this test.

4.  **Conclusion:**
    *   The prompt strictly requires an "exact match of atleast one keyword".
    *   The geographically relevant candidates fail this test.
    *   The keyword-matching candidates are geographically incorrect (not "best matching" for the specific locations).
    *   The prompt strictly requires an "exact match of atleast one keyword".
    *   The geographically relevant candidates fail this test.
    *   The keyword-matching candidates are geographically incorrect (not "best matching" for the specific locations).
    *   The keyword-matching candidates are geographically incorrect (not "best matching" for the specific locations).
    *   Therefore, no valid candidates satisfy both the semantic search intent and the strict keyword constraint.
    *   Therefore, no valid candidates satisfy both the semantic search intent and the strict keyword constraint.

```json
{"start_street_indices": [], "end_street_indices": []}
```
INFO:     127.0.0.1:53682 - "POST /chat HTTP/1.1" 200 OK







```json
{"start_street_indices": [], "end_street_indices": []}
```
INFO:     127.0.0.1:53682 - "POST /chat HTTP/1.1" 200 OK






```json
{"start_street_indices": [], "end_street_indices": []}
``` """

resp = extract_json_dict(resp_string)
print(resp)