# Faris

Faris is a bilingual AI assistant for students of the American University of Bahrain (AUBH). Ask a question in English or Arabic, and Faris answers from verified AUBH information.

**Try it: [askfaris.app](https://askfaris.app)**

The first answer can take about a minute, because the free server sleeps when nobody uses it.

## Main features

- **English and Arabic:** understands Gulf dialect and mixed Arabic-English, with a full right-to-left layout.
- **Answers with sources:** every answer about AUBH shows where it comes from and when it was last verified.
- **Verified facts first:** dates and other exact facts come straight from a checked table, with no AI writing them.
- **Easy to scan:** the direct answer first, then a short list with the important words in bold.
- **Says when it is unsure:** visa, legal, personal and unclear questions go to an AUBH office, with its contact details.
- **No account needed:** signing in only adds saved chats and an optional profile. Questions are logged without a name.
- **Staff dashboard:** staff update facts, review questions that went badly and see usage, without writing code.

Planned for Semester 2: the mobile app, the Faris character and natural voices.

## Built with

Next.js, FastAPI, Supabase (PostgreSQL and pgvector), BGE-M3 embeddings and a cloud LLM API. Hosted on Vercel and Render.

## Run it yourself

```bash
./dev.sh --mock   # the web app with sample answers: run npm install in web/ first, no keys needed
./setup.sh        # the full app: packages, keys, database and knowledge base
./dev.sh          # then open http://localhost:3000
```

More: [setup](docs/setup.md) · [deployment](docs/deployment.md) · [design](docs/design-contract.md) · [backend](backend/README.md) · [web app](web/README.md) · [database](supabase/README.md)

## Team

Capstone project (COSC 499A/B) at AUBH, supervised by Dr. Bara Alalawsh.

| Member | Role |
|---|---|
| Hana Wahban | AI and backend |
| Hamza Alkhaldi | Frontend, mobile app and mascot |
