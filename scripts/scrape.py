"""Rebuild data/companies.json from the CPCU Job Fair 2026 page on JobThai.

Run: python scripts/scrape.py   (stdlib only, ~5 min)
For each fair company it reads the open jobs, picks up to 3 (internships first)
and records how JobThai says to apply: JobThai Apply Now, external link, email, walk-in.
"""
import json, re, sys, time, urllib.request
from pathlib import Path

# companyIDs the fair page itself sends to JobThai's search API
FAIR_IDS = [83610,175967,115978,361744,99523,290358,54959,106561,43156,341799,334515,185019,124745,107778,333115,56545,195844,361882,55204,377331,63153,159880,80647,51070,220713,258609,74698,95315,356585,209869,128108,82678,58395,257856,115173,288961,357373,144119,113792,306186,154973,58752,156413,338897,356629,128331,218790,177082,379478,304033,147759,168030,384448,291497,57083,281558,185044,146177,117289,115976,91013,99651,295000,89901,352318,371510,68867,257480,396573,61438,261299,53664,384125,353108,113197,104474,126266,62530,158617,163807,30328,106649,55588,168270,252493,71172,267210,220517,165325,384802,384604,361158,349744,388290,287244,160180,384009,384531,396847,384511,155932,355354,386253]

# Checked by hand on the company's own site (no open JobThai post at scrape time)
MANUAL = {
    384511: {"name": "The Red Carbon", "site": "https://www.theredcarbon.com/work-with-us",
             "methods": ["email"], "email": "HR@theredcarbon.com",
             "how": "Jobs / Internship page: email resume + short intro to HR@theredcarbon.com, subject \"Application for [Job Title] – [Your Name]\"."},
    377331: {"name": "ABACUS digital", "site": "https://www.abacusdigital.com/career",
             "methods": ["web"], "url": "https://www.abacusdigital.com/career",
             "how": "Internship Program 2027 listed on the company careers page; apply through abacus-digital.careers-page.com."},
}

INTERN = re.compile(r"\bintern(ship)?s?\b|ฝึกงาน|นักศึกษาฝึก|สหกิจ|co-?op\b", re.I)
UA = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json", "Origin": "https://www.jobthai.com"}
Q = "query S($f: JobsSearchFilter, $o: JobOrderBy){ searchJobs(filter:$f, orderBy:$o){ data { total data { id companyID jobTitle companyName } } } }"


def http(url, body=None):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, data=body and json.dumps(body).encode(), headers=UA)
            return urllib.request.urlopen(req, timeout=30).read().decode("utf8")
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2)


def company_jobs(cid):
    jobs, page = [], 1
    while True:
        r = json.loads(http("https://api.jobthai.com/v1/graphql", {"query": Q, "variables": {
            "f": {"companyIDs": [cid], "keyword": "", "l": "th", "page": page}, "o": "UPDATED_AT_DESC"}}))
        d = r["data"]["searchJobs"]["data"]
        jobs += d["data"]
        if not d["data"] or len(jobs) >= d["total"] or page >= 10:
            return jobs
        page += 1


def job_detail(jid):
    h = http(f"https://www.jobthai.com/th/job/{jid}")
    nd = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S).group(1))
    rq = nd["props"]["apolloState"]["ROOT_QUERY"]
    return rq[next(k for k in rq if k.startswith("getJobRawData"))]["data"]


def text(html):
    s = re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>|</p>|</li>", "\n", html or ""))
    return re.sub(r"[ \t]+", " ", s.replace("&amp;", "&").replace("&nbsp;", " ")).strip()


def classify(details):
    methods, emails, urls, hows = [], [], [], []
    for d in details:
        how = text(d.get("applyMethod"))
        hows.append(how)
        low = how.lower()
        dis = d.get("disableApplyMethod") or {}
        if d.get("applyExternalLink"):
            urls.append(d["applyExternalLink"])
        if not dis.get("applyNow"):
            methods.append("jobthai")
        found = re.findall(r"[\w.+-]+@[\w-]+(?:\.[a-z]{2,})+", how + " " + text(d.get("description")), re.I)
        emails += [e for e in found if "jobthai" not in e.lower()] + ((d.get("contact") or {}).get("emails") or [])
        if (re.search(r"mail|อีเมล|@", low)) and not dis.get("trustMail"):
            methods.append("email")
        urls += [u for u in re.findall(r"https?://[\x21-\x7e]+|www\.[\x21-\x7e]+", how) if not re.search(r"jobthai|pdpa|privacy", u, re.I)]
        if urls or re.search(r"website|online|ออนไลน์|link|ลิงค์|ลิงก์|career page|สมัครผ่านเว็บ\b|ผ่านทางเว็บไซต์ของ", low):
            methods.append("web")
        if re.search(r"ด้วยตนเอง|walk-?in|สมัครโดยตรง|ทุกสาขา", low) and "ไม่รับ walk" not in low:
            methods.append("walkin")
    # real company address beats JobThai's trustmail relay, but the relay also works
    emails = sorted(set(emails), key=lambda e: "trustmail" in e)
    return [m for m in ["jobthai", "web", "email", "walkin"] if m in methods], emails, list(dict.fromkeys(urls)), hows


def main():
    out = []
    for i, cid in enumerate(FAIR_IDS, 1):
        jobs = company_jobs(cid)
        intern = [j for j in jobs if INTERN.search(j["jobTitle"])]
        details = [job_detail(j["id"]) for j in (intern or jobs)[:3]]
        methods, emails, urls, hows = classify(details)
        comp = (details[0]["company"] if details else {}) or {}
        row = {
            "id": cid,
            "name": comp.get("name") or (jobs[0]["companyName"] if jobs else str(cid)),
            "site": comp.get("website") or "",
            "jobs": len(jobs),
            "intern": [{"id": j["id"], "title": j["jobTitle"]} for j in intern],
            "methods": methods,
            "email": emails[0] if emails else "",
            "url": urls[0] if urls else "",
            "how": next((h for h in hows if h), ""),
            "sample": details[0]["_id"] if details else None,
        }
        row.update(MANUAL.get(cid, {}))
        out.append(row)
        print(f"{i}/{len(FAIR_IDS)} {row['name'][:40]} {row['methods']}", file=sys.stderr)
    dest = Path(__file__).resolve().parent.parent / "data" / "companies.json"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps({"scraped": time.strftime("%Y-%m-%d"), "companies": out}, ensure_ascii=False, indent=1), "utf8")


if __name__ == "__main__":
    main()
