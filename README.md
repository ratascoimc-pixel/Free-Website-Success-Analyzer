# A1 Website Success Analyzer — v1.6.1

A standalone web application for A1 Advertising Designs. It includes a public analyzer and a password-protected staff Repair Center. The current A1 website is unchanged. The logo is loaded from the existing A1 website's actual logo file; the estimate buttons open a report-aware estimate form.

## Update the existing Render deployment

Extract the ZIP and upload its contents directly to the repository root (where app.py and requirements.txt already are). Keep the Render Root Directory blank; no environment variable changes. Check /health and the footer for 1.6.1.

## Start on Windows (local test)

1. Install Python 3.11 or newer from python.org if needed (enable Add Python to PATH).
2. Extract this ZIP. Double-click `START-WINDOWS.bat`. On first run it installs dependencies from PyPI. Enter a staff password of at least 16 characters when prompted (visible in the command window); use a unique test password. The app runs only on your own computer at http://127.0.0.1:8000.
3. Open http://127.0.0.1:8000/ for the analyzer. Open http://127.0.0.1:8000/repair for the Repair Center. Username: admin. Close the command window to stop the local server. Internet access is needed for real scans.

## Deploy to Render (recommended pilot)

1. Extract the ZIP and upload its **contents** to a new private GitHub repository, e.g. `a1-website-success-analyzer`. `app.py`, `requirements.txt` and `render.yaml` should be at its root.
2. In Render, create a new Web Service from that repository. Python runtime, build command `pip install -r requirements.txt`, start command `uvicorn app:app --host 0.0.0.0 --port $PORT`. Use a single process and one instance in the pilot. Select a plan appropriate to traffic; the supplied blueprint specifies free for testing, if available. You can also use the blueprint, which provisions an environment password and asks for a PageSpeed key. Free services may sleep or have quotas; do not promise instant scans.
3. Under Environment set `REPAIR_USERNAME=admin` and `REPAIR_PASSWORD` to a long unique random password (minimum 16 characters). The staff page is disabled if the password is missing/short. Never put the password in the repository. Use HTTPS for remote access. Optional: `PAGESPEED_API_KEY` from Google Cloud with PageSpeed Insights API enabled. Restrict that key to the appropriate API; set quotas and budget alerts where applicable. Without a key, the server attempts the public PageSpeed API; Google may throttle or reject requests. No API key is needed for basic checks or manual discovery observations.
4. Deploy and use Render's assigned HTTPS address. First run `/health`, then the public page and `/repair`. Test your own four websites and review the findings. Once happy, add a link or button from the existing Netlify A1 site to the Render URL (replace `YOUR-RENDER-URL` with the actual assigned URL): `<a href="https://YOUR-RENDER-URL">Free Website Success Analyzer</a>`. No need to move the existing site. You can use a custom subdomain later.

## What actually runs

- Troubleshooting checks eligible same-origin links, image sources and file downloads found in sampled HTML. Repeated 404 or 410 destinations are grouped with their referring pages and labels. The free scan makes up to 12 additional destination requests and the staff scan up to 40 within their scan budgets. Blocked responses, timeouts and excluded destinations are reported as unverified or outside coverage. Staff can rescan a repair and see whether a previously missing destination responded successfully.

- Fetches the submitted public HTML page and samples up to two additional same-origin informational pages, selected from internal links and the sitemap, with DNS validation, public IP pinning, restricted ports, redirect validation, and a robots.txt policy for additional pages. Extra pages are skipped if the policy is unavailable; checkout, account, and action paths are excluded. The report lists sampled and unavailable URLs. It does not claim to crawl the entire site. It checks an origin robots.txt and a same-host declared sitemap or /sitemap.xml. Requests are read-only; query strings and fragments are stripped. Robots.txt presence does not establish crawler permission or actual indexing. No site changes or form submissions.
- Checks title, meta description, main heading, canonical presence, indexing directives, structured data syntax, image alt attributes, language, apparent control names, zoom restrictions, viewport, HTTPS, and apparent contact paths. Also flags manual reviews of content, layout, headers, accessibility and conversion flows. Initial HTML only; JS-rendered content may be missed. Some checks are heuristics, not formal conformance tests.
- The public report shows completed-test pass rate and assessment coverage separately. JSON and private comparison preserve the stricter applicable-check score. Explicit not-applicable checks are excluded. 100% requires all applicable checks passed and only describes the sampled checks. Site-level crawl and identity checks are counted once. Each finding identifies its page; comparisons flag changed page scope or check sets.
- Optional Google PageSpeed Insights runs a separate mobile Lighthouse report (performance, accessibility, SEO and best practices) using an optional server-side key. Actual API availability/quotas are not validated in the offline development environment. Dedicated browser/axe-core WCAG test runner is not included in this pilot; Lighthouse and manual review are the rendered testing path.
- Accepts custom typed or dictated search questions and provides links to Google Search, ChatGPT, Gemini, Perplexity and Copilot. The operator records actual observations and evidence manually. An optional OpenAI web-search API test runs one custom question at a time and records the actual answer, cited URLs, name and domain matches. It does not test the ChatGPT consumer interface, scrape search engines, or measure Google ranking automatically. Gemini, Perplexity and Copilot remain manual.
- Downloads JSON reports and offers print/save PDF. The estimate form sends the entire current report as a JSON attachment through Resend, with customer contact information and reply-to address, after explicit customer consent. The attachment includes all sampled page results and consented customer contact details. The browser keeps the report if delivery cannot be confirmed and offers a download/contact fallback, including consented contact details. Provider failures log only the HTTP status (not credentials or customer data) for troubleshooting. The report is customer-submitted and must be verified before quoting. There is no database, durable estimate queue, analytics collection, or recurring monitoring job in this pilot. The application keeps report data in browser memory; hosting providers can retain normal request/access logs. Avoid entering confidential information.
- Staff Repair Center imports the JSON, builds a prioritized task list, records authorization, quote, notes and manual test status, saves a local JSON job, copies a repair brief and compares same-URL rescans. This is a guided repair workflow, not an automatic source code editor. Actual fixes need authorized site access and review.

## Before public advertising

Run live tests on A1AdvertisingDesigns.com, NewPortRicheyLocksmith.com, LockAndKeyRecruiting.com and ResindoodlesStudios.com. Verify behavior on JS-rendered sites and inspect false positives. Use the W3C WCAG 2.2 AA reference and manual accessibility testing. Verify contact/booking/checkout flows with permission. For broad launch, add an edge/WAF request rate limit, per-user quotas or CAPTCHA, strict outbound network egress policy, proxy request-body limits, monitoring and abuse handling; the current process-level concurrency and request cap are a pilot guard only. Review privacy/terms and hosting limits. Keep production staff login protected, rotate passwords and consider individual staff accounts/MFA for multi-user usage. Never advertise guaranteed ranking, AI inclusion, revenue, or ADA compliance.

## Testing

`pip install pytest httpx` then `pytest -q test_scanner.py`. The included tests use controlled HTML and mocked DNS/network; live endpoints require an internet-connected deployment. References: https://developers.google.com/speed/docs/insights/v5/get-started ; https://www.w3.org/WAI/test-evaluate/ ; https://www.w3.org/WAI/WCAG22/quickref/ .

## v1.2 — update the existing Render service

Extract the update ZIP, open the existing GitHub folder `A1-Website-Success-Analyzer-v1/A1-Website-Success-Analyzer`, and upload its contents (including `static/`, not an extra parent folder). Commit to main and allow Render to redeploy. No changes to your main A1 Netlify website or existing root directory/build/start commands are required.

### Full report estimate delivery

Configure these Render environment variables, not GitHub files:
- `RESEND_API_KEY`: a sending-only API key from https://resend.com/api-keys .
- `ESTIMATE_FROM`: a sender address on a verified Resend sending domain, e.g. `A1 Website Analyzer <reports@a1advertisingdesigns.com>` only after domain verification. For a test account, use the provider's documented test sender and permitted recipient.
- `ESTIMATE_TO`: the A1 inbox that should receive every repair estimate. This is fixed server-side; visitors cannot choose the recipient.

Send a test estimate from the public analyzer with your own contact details. Confirm the email actually arrives, open the attached `A1-website-report.json`, and import it into the private repair center. The API accepting an email is not proof of inbox delivery. Check Resend delivery logs if needed. The basic scanner remains usable without email credentials; the estimate form clearly indicates delivery is not configured and offers download/contact fallback. Estimate submissions have a process-local rolling cap of 10 per hour and use idempotency keys. Before a broad public launch, add CAPTCHA/edge abuse controls, durable quota limits, delivery monitoring and an appropriate privacy notice.

### Business reach and AI discovery

Local and regional businesses enter their service area; nationwide businesses enter the country served; worldwide businesses do not need a city/country. Custom questions should include the desired market when relevant. Configure `OPENAI_API_KEY` in Render for one-query automated discovery via the Responses API web_search tool. Optional `AI_SEARCH_MODEL` defaults to `gpt-5-mini`; set to a compatible model available in your project. `AI_DAILY_LIMIT` defaults to 10 calls per rolling 24 hours, per process, and resets on service restart. This is a pilot limit, not a hard billing cap. Set provider project budget alerts and rate limits; leave the feature unconfigured if you do not want API charges. The server does not send customer contact details, target business name or website URL to the AI search endpoint (only the user-entered question; users should omit the target name/domain and private information). Results are separate from the basic score, and citations/domain/name matches are not evidence of rank or a recommendation. Test against the live API after deployment; other AI platforms remain manual.

References: https://developers.openai.com/api/docs/guides/tools-web-search ; https://resend.com/docs/api-reference/emails/send-email ; https://resend.com/docs/send-with-attachments .

## v1.3 service area selection
The public form requires an explicit Local, Regional, National or Worldwide choice. Local, Regional and National reveal a required market field and move focus to it. Worldwide hides and disables the location field. Changing the scope clears an old market value. Search questions continue to use the selected scope and market. All v1.2 integrations and configuration are retained.

## V1.4.1 hotfix

- Up to 12 MB downloaded per HTML page, with a separate 2 MB parsing budget after compacting large inline image data. Full HTML byte size remains in transfer findings.
- AI search uses required web search, additional output allowance, and distinct sanitized error messages for API authentication, permissions, configuration, quota and incomplete results.
- `/health` identifies release 1.4.1. Upload the contents of the ZIP (not the containing folder) to the deployed application directory.

## v1.4.2 in-place update

- Replace files in the same existing Render root directory; no new root or environment variable changes required for the code update.
- Clearer access-denied and rate-limit messages; no attempt to bypass website restrictions.
- Optional direct Google PageSpeed link, distinct API access and quota messages. Dedicated `PAGESPEED_API_KEY` remains recommended; this update does not create or configure a key.
- One bounded retry for explicit transient AI provider responses; no retry on billing errors or ambiguous timeouts. Safe clickable AI answer links and prior successful results remain in the JSON. Failed optional tests are recorded separately and not treated as visibility findings.

## v1.4.3 — custom questions and dictation
- Type any discovery question (up to 500 characters) or use Speak question, then review the transcription and run the search. No automatic search on microphone capture.
- Uses browser speech recognition when available (requires permission and HTTPS or localhost); browser speech services may process audio remotely. Windows + H or device keyboard dictation is a fallback. No additional server-side speech key is needed.
- Custom questions and all successful answers/errors are saved in the same JSON report; manual platform observations accept custom text too. Existing API limits still apply; AI_DAILY_LIMIT defaults to 10 requests per rolling 24 hours per server process.
- Existing root and environment variables remain unchanged. /health and the public footer show 1.4.3.

## v1.4.5 — verifiable scoring
- Every category and overall score uses passed / applicable checks, including pending checks. No rounding to 100 while pending or failed checks remain. No controls, images or buttons in initial HTML makes that specific initial-HTML check not applicable; rendered accessibility still needs review.
- Select each scanned page for Lighthouse. Its performance target is 90+ with LCP ≤2.5 s, TBT ≤200 ms and CLS ≤0.1; raw Google scores stay unchanged. Missing measurements leave the check unresolved unless a measured value fails.
- Staff Repair Center: import baseline, then rescan and import follow-up. Resolve review checks with actual evidence; automatic failures require a rescan. Download verified customer JSON or print the comparison. No automatic guarantee of rankings, speed or legal compliance.

## v1.4.5
Baseline header verification evaluates positive HTTPS HSTS max-age, nosniff, and enforced CSP restrictions on base-uri, frame-ancestors and object-src. A pass is limited to this baseline; alternative policies and overall security still need review.

## v1.4.6 — report workflow
- Lighthouse is immediately below the audit summary and immediately before the report action panel. The action panel shows completed test counts and links to AI discovery. Exports and email submission wait for active tests, but unavailable or skipped tests do not block a report. All v1.4.5 security checks remain intact.

## v1.6.1 — commercial workflow
- Public: completed-test pass rate and coverage are separate; the strict score is retained in JSON. Run all missing mobile Lighthouse tests with one button.
- Private: `/repair` (existing HTTP Basic credentials) now includes a bounded professional crawl (4–20 pages, 45-second additional-page budget), attempted broken internal page links, duplicate metadata and batch mobile/desktop Lighthouse. The same-scope follow-up action retains the original scan limit. Both professional endpoints require staff authentication.
- No automatic manual passes. Import the separate desktop evidence JSON into the follow-up verification area. Record actual results with evidence; save the job after testing. Desktop results do not change the mobile score.
- Professional crawling still does not guarantee whole-site coverage; protected and excluded URLs, timeouts and unattempted URLs remain outside the sample. Browser helper runs locally, not on the public server. No form submissions without explicit manual authorization.
- Existing Render environment and deployment settings remain unchanged. If Repair Center returns 503, set REPAIR_PASSWORD (at least 16 characters) in Render; optional REPAIR_USERNAME defaults to admin. Do not share secrets.
- Tests: `python -m pytest -q` (44 tests), `node test_scoring.js`. Live Google API, email delivery and Render deployment require live validation.
