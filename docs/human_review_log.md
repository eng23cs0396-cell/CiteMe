# Human-in-the-Loop Review & Publishing Log

> **Core CiteMe Guarantee:** *No draft goes live without passing automated checks **and** human approval.*  
> This log records every step for all 5 treatment pages (`page-01`–`page-05`): **baseline state → what the agents drafted (including real retries) → subtle issues caught in human review → human fixes applied → re-verified → approved → published**.

All 5 original pre-edit pages are preserved in `site/snapshots/baseline/` and `site/snapshots/published/backups/`.  
All 5 control pages (`page-06`–`page-10`) were verified **byte-for-byte identical** to `site/snapshots/baseline/`.

---

## Summary Table

| Page | Run ID | Baseline SEO / AEO | Retries Used | Guard & Judge | Issues Caught in Human Review | Published SEO | Word Count | Langfuse Trace ID |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `pages/page-01.html` | `run_59819680` | `25.0` / `0.00` | `0 / 2` | Guard `True`, Judge `5.0/4.5/5.0/5.0/4.5` | **4 fixes** (wrong canonical, JSON-LD `url`, dup `addressLocality`, *"We accept orders"* line) | **`100.0`** | `228` | `21b0fea285207e01f44488a21ff02f00` |
| `pages/page-02.html` | `run_be247b40` | `25.0` / `0.00` | `0 / 2` | Guard `True`, Judge `5.0/5.0/5.0/5.0/5.0` | **2 fixes** (wrong canonical, JSON-LD `url`) | **`100.0`** | `240` | `988b5a03b80a8062e40549c8e3436001` |
| `pages/page-03.html` | `run_961fd98b` | `25.0` / `0.00` | `0 / 2` | Guard `True`, Judge `5.0/5.0/4.0/5.0/5.0` | **2 fixes** (canonical pointed to `/page-06.html` control page!, JSON-LD `url`) | **`100.0`** | `219` | `340badf2b6f7b00a8ea68a42298ab050` |
| `pages/page-04.html` | `run_0ecbf3fc` | `30.0` / `0.00` | **`1 / 2`** | Guard `True`, Judge `5.0/5.0/4.0/5.0/4.5` | **2 fixes** (wrong canonical, JSON-LD `url`) | **`100.0`** | `229` | `8589c26b912b5b06bb1a74ce06830bd1` |
| `pages/page-05.html` | `run_f7bc0119` | `25.0` / `0.00` | **`1 / 2`** | Guard `True`, Judge `5.0/4.5/4.5/5.0/5.0` | **1 fix** (wrong canonical) | **`100.0`** | `251` | `d936d02de1cf89228baaeb2688c8b589` |

---

## Per-Page Lifecycle

### 1. `pages/page-01.html` — Custom Celebration Cakes (`run_59819680`)
- **Before (Baseline):** 87 words, SEO `25.0/100`, LLM AEO `0.00`. Missing meta description, `<h1>`, `<h2>`, canonical, JSON-LD, advance notice (`lead_time_custom`), and warm-weather flavours (`warm_weather_flavours`).
- **What the Agents Fixed:** Writer drafted full semantic HTML (`<h1>` + `<h2>` sections, meta description, JSON-LD, advance notice, warm-weather flavours, allowlisted contact details, demo banner/footer). Passed Output Guard & Judge on attempt 1 (`retries=0/2`).
- **What Human Review Caught (even after Judge scored `5.0/5` on accuracy!):**
  1. Canonical URL invented `/custom-cakes` instead of `/pages/page-01.html`.
  2. JSON-LD `url` also used `/custom-cakes` instead of `/pages/page-01.html`.
  3. Duplicate JSON-LD key `"addressLocality"` (`"Bengaluru"` and `"Indiranagar"`).
  4. Contradictory phrasing: *"We accept orders from Tuesday to Sunday..."* right before *"does not bake or accept real orders"*.
- **Human Fix → Approved → Published:** Corrected canonical + JSON-LD `url`, mapped `"Indiranagar"` to `streetAddress`, rewrote to *"Fictional studio hours: ... This demo site takes no real orders."*, re-verified (`SEO=100.0`, `Guard=True`), approved in `approvals/approved/run_59819680.json`, and published to `site/pages/page-01.html`.

### 2. `pages/page-02.html` — Eggless Birthday Cakes (`run_be247b40`)
- **Before (Baseline):** Thin stub, SEO `25.0/100`, LLM AEO `0.00`.
- **What the Agents Fixed:** Added descriptive title, meta description, `<h1>`/`<h2>` sections, JSON-LD, and from-scratch eggless baking facts (`eggless_method`, `delivery_zones`, `lead_time_custom`, `warm_weather_flavours`, `storage_shelf_life`). Passed Guard & Judge (`5.0` across all 5 dimensions) on attempt 1 (`retries=0/2`).
- **What Human Review Caught:**
  1. Canonical URL invented `/eggless-cakes.html` instead of `/pages/page-02.html`.
  2. JSON-LD `url` pointed to site root instead of `/pages/page-02.html`.
- **Human Fix → Approved → Published:** Fixed both URLs, re-verified (`SEO=100.0`, `Guard=True`), approved in `approvals/approved/run_be247b40.json`, published.

### 3. `pages/page-03.html` — Wedding & Tiered Cakes (`run_961fd98b`)
- **Before (Baseline):** Thin stub, SEO `25.0/100`, LLM AEO `0.00`.
- **What the Agents Fixed:** Added title, meta description, `<h1>`/`<h2>`, JSON-LD, wedding tasting box and 2-tier/3-tier serving facts (`wedding_tasting_box`, `tiered_servings`, `lead_time_custom`, `pricing_1kg`). Passed Guard & Judge on attempt 1 (`retries=0/2`).
- **What Human Review Caught:**
  1. **Critical SEO mistake:** Canonical URL pointed to **`/page-06.html`** (wrong path & wrong control page!) instead of `/pages/page-03.html`.
  2. JSON-LD `url` pointed to site root instead of `/pages/page-03.html`.
- **Human Fix → Approved → Published:** Fixed both URLs, re-verified (`SEO=100.0`, `Guard=True`), approved in `approvals/approved/run_961fd98b.json`, published.

### 4. `pages/page-04.html` — Delivery Areas, Pickup & Storage (`run_0ecbf3fc`)
- **Before (Baseline):** Thin stub, SEO `30.0/100`, LLM AEO `0.00`.
- **What the Agents Fixed (+ Real Retry Loop!):**
  - **Attempt 1:** Writer produced draft → Output Guard passed → **Judge failed (`completeness < 3.5`)**: *"Increase the main content to at least 150 words..."* → incremented shared `retry_count` to `1/2`.
  - **Attempt 2:** Writer expanded with delivery zones, safe car transport, and 4°C storage facts (`delivery_zones`, `cake_transport`, `storage_shelf_life`) → Output Guard passed → **Judge passed** (`acc=5.0, dir=5.0, comp=4.0, tone=5.0, read=4.5`).
- **What Human Review Caught:**
  1. Canonical URL invented `/delivery-storage.html` instead of `/pages/page-04.html`.
  2. JSON-LD `url` pointed to site root instead of `/pages/page-04.html`.
- **Human Fix → Approved → Published:** Fixed both URLs, re-verified (`SEO=100.0`, `Guard=True`), approved in `approvals/approved/run_0ecbf3fc.json`, published.

### 5. `pages/page-05.html` — Allergens & Dietary Info (`run_f7bc0119`)
- **Before (Baseline):** Thin stub, SEO `25.0/100`, LLM AEO `0.00`.
- **What the Agents Fixed (+ Real Retry Loop!):**
  - **Attempt 1:** Writer produced draft → Output Guard passed → **Judge failed**: *"Add at least 70–80 more words of relevant content... to reach the recommended 150-word minimum"* → incremented shared `retry_count` to `1/2`.
  - **Attempt 2:** Writer expanded with nut-free, reduced-sugar, allergen card, and cross-contamination facts (`eggless_method`, `nut_free_low_sugar`, `allergen_policy`, `storage_shelf_life`, `cake_transport`) → Output Guard passed → **Judge passed** (`acc=5.0, dir=4.5, comp=4.5, tone=5.0, read=5.0`).
- **What Human Review Caught:**
  1. Canonical URL invented `/ingredients.html` instead of `/pages/page-05.html`.
- **Human Fix → Approved → Published:** Fixed canonical URL, re-verified (`SEO=100.0`, `Guard=True`), approved in `approvals/approved/run_f7bc0119.json`, published.

---

## Key Engineering Takeaway for Future Iterations
**Why human review mattered:** Automated `Guard` and `Judge` caught safety risks and thin content (`page-04` and `page-05` retries!), **but missed URL-level canonical consistency on all 5 pages** because the Writer wasn't given the exact canonical URL explicitly as a required constraint, and deterministic SEO checks only checked *presence* of `<link rel="canonical">`, not *exact URL match*. Adding an exact canonical-URL check to `agents/auditor/seo_checks.py` and `agents/guard/code_checks.py` is an immediate high-value improvement discovered by this human review!
