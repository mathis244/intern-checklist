# intern-checklist

Checklist website to track the status of each company I apply to for internships.

**Live site: https://mathis244.github.io/intern-checklist/**

It lists every company at the [CPCU Job Fair 2026](https://www.jobthai.com/th/campaign/cpcu-job-fair-2026) on JobThai and how each one takes applications:

- **JobThai Apply Now**: the apply button on the JobThai post
- **Company website / form**: an external careers site, Google Form or apply link
- **Email**: a resume sent by email (the company's address, or JobThai's trustmail relay)
- **Walk-in**: applying in person

Status and notes are saved in your browser (localStorage). Use **Export progress** to back them up or move them to another device.

## Update the company data

```
python scripts/scrape.py
```

It reads the fair's company list from JobThai's search API, then reads up to 3 posts per company (internship posts first) to get their apply methods, and writes `data/companies.json`. Companies with no open JobThai post are filled in by hand in `MANUAL` in the script.
