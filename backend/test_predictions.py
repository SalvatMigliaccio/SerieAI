"""
Script di test per verificare le predizioni migliorate.
Esegue uno scraping delle partite e genera predizioni di esempio.
"""
import asyncio
import sys
from pathlib import Path

# Aggiungi il percorso del backend al PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent / "app"))

from app.scrapers.serie_a import scrape_matches, scrape_standings
from app.services.prediction_engine import predict_match
from app.models.schemas import Match as MatchSchema, TeamStats


async def test_predictions():
    print("=" * 80)
    print("TEST SISTEMA DI PREDIZIONE MIGLIORATO")
    print("=" * 80)
    print()
    
    # 1. Scrape matches
    print("📊 Scraping partite dalla Lega Serie A...")
    matches = await scrape_matches()
    print(f"   ✓ Trovate {len(matches)} partite\n")
    
    # Mostra partite già giocate
    finished = [m for m in matches if m.status == "finished"]
    upcoming = [m for m in matches if m.status == "upcoming"]
    
    print(f"📋 Partite già giocate: {len(finished)}")
    for m in finished[:5]:  # Mostra prime 5
        print(f"   • {m.home_team} {m.home_goals}-{m.away_goals} {m.away_team}")
    if len(finished) > 5:
        print(f"   ... e altre {len(finished) - 5}")
    print()
    
    # 2. Scrape standings (con aggiornamento partite)
    print("📈 Scraping classifiche (con aggiornamento partite già giocate)...")
    standings = await scrape_standings(matches=matches)
    print(f"   ✓ Trovate {len(standings)} squadre\n")
    
    # Mostra top 5 e ultime 3
    print("🏆 Classifica aggiornata (Top 5):")
    for s in standings[:5]:
        form_str = "".join(s.form)
        print(f"   {s.position:2d}. {s.team:20s} - {s.points:2d} pt | {s.played} giocate | Forma: {form_str}")
    print()
    
    # 3. Genera predizioni per partite upcoming
    print(f"🔮 Generando predizioni per {len(upcoming)} partite...\n")
    print("=" * 80)
    
    stats_by_code = {s.team_code: s for s in standings}
    
    for i, match in enumerate(upcoming[:10], 1):  # Prime 10 partite
        home_stats = stats_by_code.get(match.home_team_code)
        away_stats = stats_by_code.get(match.away_team_code)
        
        if not home_stats or not away_stats:
            print(f"⚠️  Saltata {match.home_team} vs {match.away_team} (statistiche mancanti)")
            continue
        
        # Genera predizione
        prediction = predict_match(match, home_stats, away_stats)
        
        # Mostra risultati
        print(f"\n{i}. {match.home_team} vs {match.away_team}")
        print(f"   📅 Data: {match.date or 'TBD'} {match.time or ''}")
        print(f"   🏠 Casa: {home_stats.position}° - {home_stats.points} pt (Forma: {''.join(home_stats.form)})")
        print(f"   ✈️  Trasferta: {away_stats.position}° - {away_stats.points} pt (Forma: {''.join(away_stats.form)})")
        print()
        print(f"   📊 PREDIZIONE:")
        print(f"      Risultato previsto: {prediction.predicted_score}")
        print(f"      Probabilità vittoria casa: {prediction.home_win_probability*100:.1f}%")
        print(f"      Probabilità pareggio: {prediction.draw_probability*100:.1f}%")
        print(f"      Probabilità vittoria trasferta: {prediction.away_win_probability*100:.1f}%")
        print(f"      Over 2.5: {prediction.over25_probability*100:.1f}%")
        print(f"      BTTS: {prediction.btts_probability*100:.1f}%")
        print(f"      Confidenza: {prediction.confidence}%")
        print(f"      Modello: {prediction.model_version}")
        
        # Determina esito più probabile
        if prediction.home_win_probability > prediction.draw_probability and prediction.home_win_probability > prediction.away_win_probability:
            outcome = f"Vittoria {match.home_team}"
        elif prediction.away_win_probability > prediction.draw_probability and prediction.away_win_probability > prediction.home_win_probability:
            outcome = f"Vittoria {match.away_team}"
        else:
            outcome = "Pareggio"
        
        print(f"      → {outcome}")
        print("-" * 80)
    
    print("\n✅ Test completato!")
    print("\nNOTE:")
    print("- Il modello ora considera la forma recente e il divario di forza")
    print("- Le statistiche sono aggiornate con le partite già giocate")
    print("- I risultati previsti variano di più (non sempre 1-2 o 2-1)")
    print("- Le probabilità riflettono meglio le differenze tra le squadre")
    print()


if __name__ == "__main__":
    asyncio.run(test_predictions())
