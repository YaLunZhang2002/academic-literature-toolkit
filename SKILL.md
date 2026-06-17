---
name: academic-literature-toolkit
description: Researches literature from OpenAlex, filters by publication year and Quartile, reconstructs abstracts for claim validation, recommends target journals, and downloads selected PDFs via proxy.
---

# Academic Literature Toolkit

Use this skill to:
1. Verify specific scientific claims in your draft by retrieving supporting abstracts.
2. Explore scientific domains, find high-quality references, and receive intelligent recommendations for target publishing journals.
3. Fetch paywalled articles on-demand via the campus network proxy at `<YOUR_PROXY_IP>` without breaking system VPN connections.

---

## 1. Input parameters

Configuration details can be supplied in a prompt or via environment variables:
- `mode`: `"support"` (for claim validation) or `"explore"` (for field exploration).
- `query`: The academic statement to verify or the research topic to explore.
- `year`: The earliest publication year (default: `2020`).
- `quartile`: The minimum journal quartile to filter: `Q1`, `Q2`, `Q3`, or `Q4` (Q1 aligns with top 25% citation percentiles, corresponding roughly to CAS Zone 1/2).
- `proxy`: The school network gateway IP and port (default: `<YOUR_PROXY_IP>:7890`).

---

## 2. Workflows

### Mode A: Claim Support Verification (mode="support")

Use this mode when you need to verify a specific argument or statement in your draft and extract quotes from peer-reviewed literature.

**Execution steps**:
1. Clean the statement, extract keywords, and search OpenAlex.
2. Filter journals based on the `quartile` threshold and `year` limits.
3. Reconstruct the abstract texts and search for sentences matching at least 2 keywords.
4. Generate the report `paper_rewriting_output/search_results.md` listing the matched papers, the journal info, and the highlighted supporting quotes.
5. Provide the exact command to download the PDF for any specific paper if the user requests it.

Command execution:
```bash
python literature_tool.py --mode support --query "YOUR CLAIM HERE" --year 2021 --quartile Q2
```

---

### Mode B: Domain Exploration & Journal Recommendation (mode="explore")

Use this mode to get a broad overview of a research topic and see which top-tier journals are publishing in this area.

**Execution steps**:
1. Query OpenAlex for SOTA publications matching the topic keyword.
2. Filter the matching pool using year and quartile parameters.
3. Aggregate the sources (journals) of the top matching papers to rank them.
4. Output a ranked list of recommended journals showing the publication count and their quartile rank.
5. Write the list of high-citation SOTA papers to `paper_rewriting_output/search_results.md`.

Command execution:
```bash
python literature_tool.py --mode explore --query "UAV dual source thermal infrared remote sensing" --year 2020 --quartile Q1
```

---

## 3. Selective Proxy PDF Downloader (On-Demand)

To bypass the VPN paradox (main model traffic going through VPN, publisher download requiring campus IP authentication), the Python downloader script uses selective proxy routing.

When you want to download a specific PDF from the search results, execute the download command with the paper's OpenAlex work ID:
```bash
python literature_tool.py --download --id W4294029402 --proxy <YOUR_PROXY_IP>:7890
```
This routes ONLY the publisher HTTP request through `<YOUR_PROXY_IP>` while keeping your main LLM connection active on the default VPN.

---

## 4. Required Outputs

- `paper_rewriting_output/search_results.md` (Contains the support quotes or journal recommendations)
- `paper_rewriting_output/reference_materials/[Paper Title].pdf` (Only when explicitly downloaded on-demand)
