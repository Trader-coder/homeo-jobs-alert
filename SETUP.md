# Setup (about 10 minutes, one time)

1. **Gmail app password**: Google Account > Security > turn on 2-Step Verification, then
   search "App passwords", create one (name it "job alerts"), copy the 16-character code.
2. **GitHub**: sign up at github.com (free), create a **private** repository named `homeo-jobs-alert`.
3. **Upload files**: in the repo click Add file > Upload files, and drag in everything from this folder
   (`scanner.py`, `requirements.txt`, `data/seen.json`, and the `.github/workflows/monitor.yml` file;
   keep that exact folder path). Commit.
4. **Add secrets**: repo Settings > Secrets and variables > Actions > New repository secret:
   - `GMAIL_ADDRESS` = your Gmail address
   - `GMAIL_APP_PASSWORD` = the 16-character code
5. **Test**: Actions tab > "BHMS job alerts" > Run workflow. You should get an email within a few minutes
   listing current notices (or nothing if none match yet).

After that it runs by itself: instant alert (checked every 6 hours) when a new BHMS/Homoeopathy
notice appears, plus a digest every Monday 9 AM IST. Your laptop is never needed.

Note: GitHub pauses scheduled runs after 60 days of no repo activity; the bot's own commits usually
prevent this, and if it happens just click "Enable workflow".
