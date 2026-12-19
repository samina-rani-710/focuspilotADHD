# Deploy steps and final submission checklist

## A. Push to GitHub
```bash
cd focuspilot
git init && git add . && git commit -m "FocusPilot MVP"
git branch -M main
git remote add origin https://github.com/<your-user>/focuspilot.git
git push -u origin main
```
Create the empty repo on github.com first (public). Check that `.env` and `.streamlit/secrets.toml` are NOT in the repo. Fill in the team names and add screenshots to the README first.

## B. Deploy on Streamlit Community Cloud
1. Go to https://share.streamlit.io and sign in with GitHub.
2. Click **Create app** → **Deploy a public app from GitHub**.
3. Repository: `<your-user>/focuspilot`, Branch: `main`, Main file path: `app.py`.
4. Click **Advanced settings**: choose **Python 3.11**, and in **Secrets** paste:
   ```toml
   ANTHROPIC_API_KEY = "your-real-key"
   ```
5. Click **Deploy**. Wait for the build, then open the app and click **Try Demo Mode** to verify.
6. Copy the `https://<name>.streamlit.app` link.

Tips: Demo Mode works even without the secret. Set a spend limit on your Anthropic key, since the app is public. To change the key later: App menu → Settings → Secrets.

**Fallback: Hugging Face Spaces.** Create a new Space with the Streamlit SDK, upload the repo files, and add `ANTHROPIC_API_KEY` under Settings → Variables and secrets. Check the Space's README metadata asks for `app_file: app.py`.

## C. Submission checklist
Open every link in an **incognito window** and tick it off.

| # | Item | Link (paste here) | Opens in incognito? |
|---|---|---|---|
| 1 | GitHub repo (public, README, no secrets) | | [ ] |
| 2 | PRD (`FocusPilot_PRD.docx`, shared "anyone with link" if on Drive) | | [ ] |
| 3 | Live app (Demo Mode works) | | [ ] |
| 4 | Slides (shared "anyone with link") | | [ ] |
| 5 | Video (Unlisted/public, plays with audio) | | [ ] |

Final checks:
- [ ] `python -m pytest` passes on a fresh clone
- [ ] README has team names and screenshots
- [ ] No API key anywhere in the repo history
- [ ] Disclaimer visible in the app
- [ ] Golden demo run once on the deployed app, at phone width too
