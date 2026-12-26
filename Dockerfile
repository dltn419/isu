FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py league.py league_traders.py league_market.py classroom_engine.py market_expectations.py classroom_guides.py game_reset.py bond_income.py breaking_news.py classroom_progression.py news_reading.py etf_portfolio.py game_finale.py ai_spectator.py ./
COPY static ./static
ENV PYTHONUNBUFFERED=1
ENV PORT=8000
CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]

