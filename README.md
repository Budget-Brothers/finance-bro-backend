# Finance Bro backend

The API behind the Finance Bro Chrome extension. It tracks a user's weekly and monthly budget and Amazon purchases,
can read Amazon order emails from Gmail, and writes the nudges shown on product pages and at checkout.

## Live server

https://finance-bro-backend-hz84.onrender.com (see every endpoint at [/docs](https://finance-bro-backend-hz84.onrender.com/docs))

- Call `POST /v1/users` once and keep the `api_token`. Send it on every request as `Authorization: Bearer <token>`.
- Users can reply to a nudge with `POST /v1/nudges/{nudge_id}/chat`. Nothing is saved, so send every message
  since the nudge each time, oldest first: `"user"` for what they typed and `"assistant"` for earlier replies.
  The last one has to be from the user. There's an example on `/docs`.
- It's on Render's free plan, so it sleeps after 15 minutes with no traffic. The first request after that can take
  about 50 seconds.
- Any Google account can connect Gmail, but Google first shows a "Google hasn't verified this app" warning
  (click Advanced, then Go to finance-bro-backend-hz84.onrender.com). The app isn't verified by Google, so it's
  limited to 100 Gmail users.

## Running it

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/uvicorn app.main:app --reload
```

The server runs at http://localhost:8000. Go to http://localhost:8000/docs to see and try every endpoint.

To try the whole flow, keep the server running and run this in another terminal:

```bash
.venv/bin/python scripts/walkthrough.py
```

To run it against the live server instead:

```bash
SERVER_URL=https://finance-bro-backend-hz84.onrender.com .venv/bin/python scripts/walkthrough.py
```

## Keys

Without keys it still works, but the nudges are simple templates and Gmail receipts aren't imported. Put these in `backend/.env`:

- **Groq** (for AI nudges and reading Gmail receipts): make a free key at https://console.groq.com, then set `GROQ_API_KEY` and `LLM_PROVIDER=groq`.
- **Gmail** (optional): in https://console.cloud.google.com, turn on the Gmail API and make a "Web application"
  OAuth client with the redirect URL `http://localhost:8000/v1/gmail/callback`. Add testers as test users, then
  set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.
- **TOKEN_ENCRYPTION_KEY** (needed for Gmail): make one with
  `.venv/bin/python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`

## Production

To deploy on Render, use the `render.yaml` blueprint (New → Blueprint on render.com) and fill in the values it asks for.

Contact Salil Khanna for backend hosting details.
