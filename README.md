# Academic Literature Toolkit Custom Skill

A custom academic assistant skill for LLM agents (such as Antigravity / Claude) to research literature from OpenAlex, verify scientific claims, recommend target publishing journals (aligned with CAS Tiers / 中科院分区), and selectively download paywalled PDFs using a campus proxy.

## Features

1. **Claim Support Mode (`mode="support"`)**: Input an academic statement, and the skill will retrieve matching abstracts, extract sentences matching the key concepts, highlight supporting quotes, and output a structured verification report.
2. **Domain Exploration Mode (`mode="explore"`)**: Input a research field or topic, and the skill will summarize high-citation papers, aggregate journals publishing in the field, and recommend target publishing journals.
3. **CAS Tier Quartile Alignment**: The quartile rating is mapped against the **Chinese Academy of Sciences (CAS) Tiers (中科院分区)** using the 2-year mean citedness (Impact Factor) proxy. It also integrates a mega-journal penalty list to prevent high-volume multidisciplinary journals (e.g., *Sustainability*, *Scientific Reports*, *Buildings*) from polluting Q1 results.
4. **Resilient Multi-Source Downloader**: Downloads papers selectively via a university LAN proxy (`--proxy`). It fetches all available PDF sources (both primary publisher links and green open-access repositories) and tries them sequentially.

## Structure

- `SKILL.md`: The agent instruction and execution trigger definitions.
- `scripts/literature_tool.py`: The Python core engine executing OpenAlex API queries and handles PDF downloading.

## Local Configuration

When deploying the skill:
1. Make sure to edit the default IP in `SKILL.md` and `scripts/literature_tool.py` to match your actual campus network proxy (e.g. `10.10.10.10:7890` or `<YOUR_PROXY_IP>:<PORT>`).
2. Run the script:
   ```bash
   python scripts/literature_tool.py --mode explore --query "hyperspectral UAV MCDA" --year 2025
   ```
