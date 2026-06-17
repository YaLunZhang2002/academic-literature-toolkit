import os
import sys
import json
import re
import urllib.parse
import requests

# OpenAlex API Base URL
OPENALEX_API = "https://api.openalex.org"

# Cache file for journal quartiles
CACHE_FILE = os.path.join(os.path.dirname(__file__), "journal_cache.json")

def load_cache():
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_cache(cache):
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
    except:
        pass

def fetch_json(url, proxies=None):
    try:
        headers = {"User-Agent": "AcademicTool/1.0 (mailto:agent@example.com)"}
        # In requests, proxies is a dict like {"http": "http://...", "https": "http://..."}
        r = requests.get(url, headers=headers, proxies=proxies, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"Network request error: {e}", file=sys.stderr)
        return None

def get_journal_quartile(journal_name, cache):
    if not journal_name:
        return "Unknown"
    
    if journal_name in cache:
        return cache[journal_name]
    
    # Query OpenAlex for the source metrics
    query_url = f"{OPENALEX_API}/sources?search={urllib.parse.quote(journal_name)}"
    data = fetch_json(query_url)
    
    quartile = "Q3" # Default fallback
    if data and "results" in data and len(data["results"]) > 0:
        source = data["results"][0]
        # Check summary stats
        summary = source.get("summary_stats", {})
        
        # 2yr_mean_citedness is the 2-year mean citation count per paper,
        # which acts as a proxy for the journal's Impact Factor (IF).
        if_factor = summary.get("2yr_mean_citedness") or 2.0
        
        # Approximate mapping to Chinese Academy of Sciences (CAS) Tiers:
        # CAS 1区 (Q1): Top journals (IF >= 7.0, e.g. RSE, ISPRS, top IEEE Transactions)
        # CAS 2区 (Q2): High quality (4.0 <= IF < 7.0, e.g. Remote Sensing, JSTARS)
        # CAS 3区 (Q3): Standard (2.0 <= IF < 4.0, e.g. Scientific Reports, Sustainability, Buildings)
        # CAS 4区 (Q4): Low impact / local (IF < 2.0)
        if if_factor >= 7.0:
            quartile = "Q1"
        elif if_factor >= 4.0:
            quartile = "Q2"
        elif if_factor >= 2.0:
            quartile = "Q3"
        else:
            quartile = "Q4"
            
        # Downgrade mega-journals and high-volume multidisciplinary/applied journals
        # that are notoriously classified as 3区/4区 in the CAS system.
        mega_keywords = [
            "sustainability", "scientific reports", "plos one", "ieee access", "heliyon", 
            "buildings", "atmosphere", "sensors", "water", "energies", "applied sciences", 
            "nanomaterials", "bioengineering", "processes", "materials", "molecules", "mdpi"
        ]
        j_lower = journal_name.lower()
        is_mega = any(kw in j_lower for kw in mega_keywords)
        
        if is_mega and quartile in ["Q1", "Q2"]:
            quartile = "Q3"
            
    cache[journal_name] = quartile
    save_cache(cache)
    return quartile

def reconstruct_abstract(inverted_index):
    if not inverted_index:
        return ""
    try:
        # inverted_index is {"word": [pos1, pos2, ...]}
        positions = []
        for word, idxs in inverted_index.items():
            for idx in idxs:
                positions.append((idx, word))
        positions.sort()
        return " ".join([word for idx, word in positions])
    except:
        return ""

def extract_keywords(claim):
    # Basic stop words removal
    stopwords = {"in", "on", "at", "of", "for", "with", "a", "an", "the", "and", "or", "but", "is", "are", "was", "were", "to", "by", "that", "this", "these", "those", "using", "based", "from"}
    words = re.findall(r"\b[a-zA-Z]{3,}\b", claim.lower())
    keywords = [w for w in words if w not in stopwords]
    return list(set(keywords))

def search_literature(query, start_year=2020, min_quartile="Q4"):
    cache = load_cache()
    
    # Standardize query
    encoded_query = urllib.parse.quote_plus(query)
    url = f"{OPENALEX_API}/works?search={encoded_query}&filter=publication_year:{start_year}-&sort=cited_by_count:desc&per_page=15"
    
    print(f"Searching OpenAlex database for: '{query}'...")
    data = fetch_json(url)
    
    if not data or "results" not in data:
        print("No results returned from database.")
        return []
        
    results = []
    quartile_ranks = {"Q1": 4, "Q2": 3, "Q3": 2, "Q4": 1, "Unknown": 0}
    min_rank = quartile_ranks.get(min_quartile, 1)

    for item in data["results"]:
        title = item.get("title", "Untitled")
        year = item.get("publication_year", "Unknown")
        doi = item.get("doi", "")
        id_openalex = item.get("id", "").split("/")[-1]
        
        # Extract journal
        locations = item.get("locations", [])
        journal_name = "Unknown Journal"
        pdf_url = ""
        is_oa = False
        
        best_priority = -1
        for loc in locations:
            if loc.get("pdf_url") and not pdf_url:
                pdf_url = loc.get("pdf_url")
            if loc.get("is_oa"):
                is_oa = True
                
            source = loc.get("source")
            if source and source.get("display_name"):
                stype = source.get("type", "")
                priority = 0
                if stype == "journal":
                    priority = 3
                elif stype == "conference":
                    priority = 2
                elif stype == "repository":
                    priority = 1
                else:
                    priority = 0
                
                if priority > best_priority:
                    best_priority = priority
                    journal_name = source.get("display_name")
                
        quartile = get_journal_quartile(journal_name, cache)
        if quartile_ranks.get(quartile, 0) < min_rank:
            continue # Filter out below quartile threshold
            
        abstract = reconstruct_abstract(item.get("abstract_inverted_index", {}))
        cited_by = item.get("cited_by_count", 0)
        
        results.append({
            "id": id_openalex,
            "title": title,
            "year": year,
            "journal": journal_name,
            "quartile": quartile,
            "doi": doi,
            "abstract": abstract,
            "pdf_url": pdf_url,
            "is_oa": is_oa,
            "cited_by": cited_by
        })
        
    return results

def run_support_mode(claim, start_year, min_quartile):
    keywords = extract_keywords(claim)
    print(f"Extracted search keywords: {keywords}")
    
    # We search using a combined query
    search_query = " ".join(keywords[:5])
    articles = search_literature(search_query, start_year, min_quartile)
    
    report = []
    report.append(f"# 学术观点支撑性分析报告\n")
    report.append(f"**待验证的观点声明**：\n> {claim}\n")
    report.append(f"**检索与筛选条件**：发表年份 >= {start_year}，期刊分区阈值 >= {min_quartile}\n")
    report.append(f"## 文献支撑分析结果\n")
    
    if not articles:
        report.append("未检索到符合条件的支撑文献。请尝试调整关键词或降低筛选门槛。")
        return "\n".join(report)
        
    for idx, art in enumerate(articles, 1):
        abstract = art["abstract"]
        title = art["title"]
        journal = art["journal"]
        year = art["year"]
        quartile = art["quartile"]
        doi = art["doi"]
        cited = art["cited_by"]
        
        # Check abstract sentences for keywords to highlight support
        supporting_sentences = []
        if abstract:
            sentences = re.split(r"(?<=[.!?])\s+", abstract)
            for sent in sentences:
                # Count how many keywords match this sentence
                matches = sum(1 for kw in keywords if kw in sent.lower())
                if matches >= 2: # Matches at least two keywords
                    supporting_sentences.append(sent)
                    
        report.append(f"### [{idx}] {title}")
        report.append(f"- **期刊与年份**: *{journal}* ({year}) | **分区**: `{quartile}` | **引用量**: {cited}")
        report.append(f"- **DOI**: [{doi}]({doi})")
        report.append(f"- **是否开源 (OA)**: {'是 (Yes)' if art['is_oa'] else '否 (No)'}")
        
        if supporting_sentences:
            report.append(f"- **支撑性论据摘录**:")
            for sent in supporting_sentences[:3]:
                # Simple markdown bolding for keywords
                bolded_sent = sent
                for kw in keywords:
                    bolded_sent = re.sub(rf"\b({kw})\b", r"**\1**", bolded_sent, flags=re.IGNORECASE)
                report.append(f"  > ... {bolded_sent} ...")
        else:
            # Fallback to abstract
            trunc_abstract = abstract[:200] + "..." if len(abstract) > 200 else abstract
            report.append(f"- **摘要概述**: {trunc_abstract}")
            
        # Append download command
        download_cmd = f"python literature_tool.py --download --id {art['id']} --proxy <YOUR_PROXY_IP>:7890"
        report.append(f"- **按需下载命令**:")
        report.append(f"  ```bash\n  {download_cmd}\n  ```\n")
        
    return "\n".join(report)

def run_explore_mode(query, start_year, min_quartile):
    articles = search_literature(query, start_year, min_quartile)
    
    report = []
    report.append(f"# 学术领域前沿探索报告\n")
    report.append(f"**探索领域方向**：'{query}'\n")
    report.append(f"**检索与筛选条件**：发表年份 >= {start_year}，期刊分区阈值 >= {min_quartile}\n")
    
    if not articles:
        report.append("未在该领域检索到文献。")
        return "\n".join(report)
        
    # Analyze publishing journals (Journal recommendation)
    journals = {}
    for art in articles:
        j = art["journal"]
        q = art["quartile"]
        if j not in journals:
            journals[j] = {"count": 0, "quartile": q}
        journals[j]["count"] += 1
        
    sorted_journals = sorted(journals.items(), key=lambda x: x[1]["count"], reverse=True)
    
    report.append("## 智能推荐投稿目标期刊 (Target Journals)")
    report.append("基于该领域高频发表的文献来源，推荐以下目标期刊：\n")
    report.append("| 推荐名次 | 期刊名称 | 发文匹配频次 | 预估分区 (Quartile) |")
    report.append("|:---:|:---|:---:|:---:|")
    for r_idx, (j_name, j_meta) in enumerate(sorted_journals[:5], 1):
        report.append(f"| {r_idx} | **{j_name}** | {j_meta['count']} 篇 | `{j_meta['quartile']}` |")
    
    report.append("\n## 高被引核心论文列表\n")
    for idx, art in enumerate(articles[:10], 1):
        report.append(f"### {idx}. {art['title']}")
        report.append(f"- **来源**: *{art['journal']}* ({art['year']}) | **分区**: `{art['quartile']}` | **引用量**: {art['cited_by']}")
        report.append(f"- **DOI**: [{art['doi']}]({art['doi']})")
        report.append(f"- **按需下载命令**: `python literature_tool.py --download --id {art['id']} --proxy <YOUR_PROXY_IP>:7890`\n")
        
    return "\n".join(report)

def download_pdf(work_id, proxy_str=None):
    # Fetch work details first
    url = f"{OPENALEX_API}/works/{work_id}"
    print(f"Fetching paper details from OpenAlex for ID: {work_id}...")
    work = fetch_json(url)
    if not work:
        print("Error: Could not retrieve work metadata.")
        return
        
    title = work.get("title", "downloaded_paper")
    cleaned_title = re.sub(r'[\\/*?:"<>|]', "", title)[:50]
    
    # Resolve all unique PDF URLs
    pdf_urls = []
    locations = work.get("locations", [])
    for loc in locations:
        url = loc.get("pdf_url")
        if url and url not in pdf_urls:
            pdf_urls.append(url)
            
    if not pdf_urls:
        # Fallback to doi
        doi = work.get("doi")
        if doi:
            print(f"Direct PDF link not found in metadata. Attempting to download via DOI: {doi}")
            pdf_urls.append(doi)
            
    if not pdf_urls:
        print("Error: No download links found in OpenAlex metadata.")
        return

    # Setup proxies
    proxies = None
    if proxy_str:
        print(f"Configuring Selective Proxy routing to use campus gateway: {proxy_str}")
        proxies = {
            "http": f"http://{proxy_str}",
            "https": f"http://{proxy_str}"
        }

    # Save Path
    output_dir = r"d:\antigravity projects\paper_rewriting_output\reference_materials"
    os.makedirs(output_dir, exist_ok=True)
    save_path = os.path.join(output_dir, f"{cleaned_title}.pdf")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
        "Connection": "keep-alive"
    }
    
    success = False
    for url in pdf_urls:
        print(f"Attempting to download PDF from: {url}")
        try:
            r = requests.get(url, headers=headers, proxies=proxies, timeout=30, stream=True)
            r.raise_for_status()
            with open(save_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
            print(f"Successfully downloaded PDF to: {save_path}")
            success = True
            break
        except Exception as e:
            print(f"Download from {url} failed: {e}")
            
    if not success:
        print("Error: All download attempts failed.")
        print("Please check if the proxy server <YOUR_PROXY_IP> is online, or if the PDF requires authentication.")

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Academic Literature Toolkit")
    parser.add_argument("--mode", choices=["support", "explore"], default="explore")
    parser.add_argument("--query", type=str, help="Search query or statement")
    parser.add_argument("--year", type=int, default=2020, help="Start year")
    parser.add_argument("--quartile", choices=["Q1", "Q2", "Q3", "Q4"], default="Q4", help="Minimum quartile")
    parser.add_argument("--download", action="store_true", help="Trigger download mode")
    parser.add_argument("--id", type=str, help="OpenAlex Work ID to download")
    parser.add_argument("--proxy", type=str, help="Proxy host:port (e.g. <YOUR_PROXY_IP>:7890)")
    
    args = parser.parse_args()
    
    if args.download:
        if not args.id:
            print("Error: --id is required for download mode.")
            sys.exit(1)
        download_pdf(args.id, args.proxy)
        sys.exit(0)
        
    if not args.query:
        print("Error: --query is required for search mode.")
        sys.exit(1)
        
    if args.mode == "support":
        report = run_support_mode(args.query, args.year, args.quartile)
    else:
        report = run_explore_mode(args.query, args.year, args.quartile)
        
    output_dir = r"d:\antigravity projects\paper_rewriting_output"
    os.makedirs(output_dir, exist_ok=True)
    report_path = os.path.join(output_dir, "search_results.md")
    
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
        
    print(f"\nCompleted! Academic report written to: {report_path}")

if __name__ == "__main__":
    main()
