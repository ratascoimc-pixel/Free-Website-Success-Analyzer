# A1 Website Success Analyzer — v1.1 pilot

A standalone web application for A1 Advertising Designs. It includes a public analyzer and a password-protected staff Repair Center. The current A1 website is unchanged. The logo is loaded from the existing A1 website's actual logo file; the contact buttons go to the existing contact page.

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

- Fetches a public HTML page (one URL) with DNS validation, public IP pinning, restricted ports and redirect validation. It checks an origin robots.txt and a same-host declared sitemap or /sitemap.xml. Requests are read-only; query strings and fragments are stripped. Robots.txt presence does not establish crawler permission or actual indexing. No site changes or form submissions.
- Checks title, meta description, main heading, canonical presence, indexing directives, structured data syntax, image alt attributes, language, apparent control names, zoom restrictions, viewport, HTTPS, and apparent contact paths. Also flags manual reviews of content, layout, headers, accessibility and conversion flows. Initial HTML only; JS-rendered content may be missed. Some checks are heuristics, not formal conformance tests.
- Basic score = passed / (passed + failed) × 100, rounded. Review-only checks excluded; categories with no pass/fail tests are marked Review. It is not a composite business success metric, Google ranking or AI visibility score. Applicable check sets can change; comparisons flag this.
- Optional Google PageSpeed Insights runs a separate mobile Lighthouse report (performance, accessibility, SEO and best practices) using an optional server-side key. Actual API availability/quotas are not validated in the offline development environment. Dedicated browser/axe-core WCAG test runner is not included in this pilot; Lighthouse and manual review are the rendered testing path.
- Generates three customer-style search queries and links to Google Search, ChatGPT, Gemini, Perplexity and Copilot. The operator records actual observations and evidence manually. This version does not call AI APIs, scrape search engines, measure Google rank automatically, or claim actual AI mentions without evidence.
- Downloads JSON reports and offers print/save PDF. The existing A1 contact form receives repair requests separately; the report is not automatically attached or transmitted. Users can download it and provide it to A1. There is no database, analytics collection, automatic email, or recurring monitoring job in this pilot. The application keeps report data in browser memory; hosting providers can retain normal request/access logs. Avoid entering confidential information.
- Staff Repair Center imports the JSON, builds a prioritized task list, records authorization, quote, notes and manual test status, saves a local JSON job, copies a repair brief and compares same-URL rescans. This is a guided repair workflow, not an automatic source code editor. Actual fixes need authorized site access and review.

## Before public advertising

Run live tests on A1AdvertisingDesigns.com, NewPortRicheyLocksmith.com, LockAndKeyRecruiting.com and ResindoodlesStudios.com. Verify behavior on JS-rendered sites and inspect false positives. Use the W3C WCAG 2.2 AA reference and manual accessibility testing. Verify contact/booking/checkout flows with permission. For broad launch, add an edge/WAF request rate limit, per-user quotas or CAPTCHA, strict outbound network egress policy, proxy request-body limits, monitoring and abuse handling; the current process-level concurrency and request cap are a pilot guard only. Review privacy/terms and hosting limits. Keep production staff login protected, rotate passwords and consider individual staff accounts/MFA for multi-user usage. Never advertise guaranteed ranking, AI inclusion, revenue, or ADA compliance.

## Testing

`pip install pytest httpx` then `pytest -q test_scanner.py`. The included tests use controlled HTML and mocked DNS/network; live endpoints require an internet-connected deployment. References: https://developers.google.com/speed/docs/insights/v5/get-started ; https://www.w3.org/WAI/test-evaluate/ ; https://www.w3.org/WAI/WCAG22/quickref/ .
