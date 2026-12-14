# BookSphereV2
Clean rebuild of the supplied Flask project. Python 3.12 recommended.

## macOS setup
Open this folder in VS Code and run:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -c 'import secrets; print(secrets.token_hex(32))'
```
Paste the generated value into SECRET_KEY in .env. Add your own API keys and a Gemini model available to your account. Then run `python app.py` and open http://127.0.0.1:5001. Select .venv/bin/python in VS Code. If Python 3.12 is unavailable, install it with `brew install python@3.12` (requires Homebrew).

A new database is created automatically. Old account data and credentials are not included. Gemini is initialized only on first AI request. Google Books requires internet access and may delay pages that request recommendations. API functionality and dependency installation require testing on your machine. Local development only; not a production deployment.

## Editorial update
The authenticated workspace uses the warm Custom Hybrid theme. The header theme switch is saved in the browser. Google Books search falls back to Open Library, including saving Open Library results. No API key is required for Open Library. Gemini still needs a valid key and supported model. Goals use the existing session-based storage. Reading streaks and calendar activity are not fabricated: the existing database does not track daily reading events. Python compilation, Jinja parsing and mocked fallback tests were run; live API and full Flask/browser tests require installed dependencies and internet access.
