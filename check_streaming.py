import csv
import json
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import requests

TMDB_API_KEY = os.getenv("TMDB_API_KEY")
COUNTRY = os.getenv("COUNTRY_CODE", "FR")
SMTP_SERVER = os.getenv("SMTP_SERVER")
SMTP_PORT = int(os.getenv("SMTP_PORT", 465))
EMAIL_SENDER = os.getenv("EMAIL_SENDER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
EMAIL_RECEIVER = os.getenv("EMAIL_RECEIVER")

WATCHLIST_FILE = "watchlist.csv"
HISTORY_FILE = "notified_movies.json"

# Liste des plateformes françaises autorisées (tu peux supprimer les lignes des plateformes que tu n'as pas)
MY_SUBSCRIPTIONS = [
    "Netflix",
    "Amazon Prime Video",
    "Disney Plus",
    "Canal+",
    "Max",
    "Arte",
    "France TV",
    "Paramount Plus",
    "Apple TV Plus",
    "Ciné+ OCS",
]


def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_history(history):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def search_tmdb_movie(title, year):
    url = "https://api.themoviedb.org/3/search/movie"
    params = {
        "api_key": TMDB_API_KEY,
        "query": title,
        "year": year,
        "language": "fr-FR",
    }
    response = requests.get(url, params=params, timeout=10).json()
    results = response.get("results", [])
    return results[0]["id"] if results else None


def get_svod_providers(movie_id):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}/watch/providers"
    params = {"api_key": TMDB_API_KEY}
    response = requests.get(url, params=params, timeout=10).json()

    country_data = response.get("results", {}).get(COUNTRY, {})
    flatrate = country_data.get("flatrate", [])
    providers = [p["provider_name"] for p in flatrate]

    if MY_SUBSCRIPTIONS:
        providers = [p for p in providers if p in MY_SUBSCRIPTIONS]

    return providers


def send_email_alert(new_availabilities):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = (
        f"🎬 StreamBoxd : {len(new_availabilities)} film(s) disponible(s) !"
    )
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECEIVER

    items_html = ""
    for item in new_availabilities:
        platforms = ", ".join(item["providers"])
        items_html += f"""
        <li style="margin-bottom: 12px;">
            <strong>{item['title']} ({item['year']})</strong><br>
            Disponible sur : <span style="color: #00e054; font-weight: bold;">{platforms}</span>
        </li>
        """

    html_content = f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #1f2937;">
        <h2>🍿 Bonne nouvelle pour ta Watchlist Letterboxd !</h2>
        <p>Les films suivants sont désormais inclus dans un abonnement streaming (hors VOD) :</p>
        <ul>{items_html}</ul>
        <p style="font-size: 12px; color: #6b7280;">Alerte générée automatiquement par StreamBoxd.</p>
      </body>
    </html>
    """

    msg.attach(MIMEText(html_content, "html"))

    with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT) as server:
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_SENDER, EMAIL_RECEIVER, msg.as_string())
    print(f"✅ E-mail envoyé avec succès à {EMAIL_RECEIVER} !")


def run_check():
    if not os.path.exists(WATCHLIST_FILE):
        print(f"❌ Fichier {WATCHLIST_FILE} introuvable.")
        return

    history = load_history()
    new_availabilities = []

    with open(WATCHLIST_FILE, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            title = row.get("Name")
            year = row.get("Year")
            movie_key = f"{title}_{year}"

            if movie_key in history:
                continue

            print(f"🔍 Vérification : {title} ({year})...")
            movie_id = search_tmdb_movie(title, year)
            if not movie_id:
                continue

            providers = get_svod_providers(movie_id)
            if providers:
                print(
                    f"   ✨ DISPONIBLE sur : {', '.join(providers)}"
                )
                new_availabilities.append(
                    {"title": title, "year": year, "providers": providers}
                )
                history[movie_key] = providers

    if new_availabilities:
        send_email_alert(new_availabilities)
        save_history(history)
    else:
        print("😴 Aucune nouvelle sortie SVOD aujourd'hui.")


if __name__ == "__main__":
    run_check()
