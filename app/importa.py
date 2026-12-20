"""Import da terminale.

Uso:
    python -m app.importa pratica  data/prenotazione_demo_conforme_word.json
    python -m app.importa bonifici data/movimenti_bancari_demo_conforme_word.csv
"""
import json
import sqlite3
import sys

from app.db import connect, init_db
from app.importers import ErroreImport, importa_bonifici, importa_pratica, leggi_csv


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("pratica", "bonifici"):
        print(__doc__)
        sys.exit(1)
    comando, percorso = sys.argv[1], sys.argv[2]

    conn = connect()
    init_db(conn)

    if comando == "pratica":
        with open(percorso, encoding="utf-8") as f:
            dati = json.load(f)
        try:
            importa_pratica(conn, dati)
        except (ErroreImport, ValueError, sqlite3.IntegrityError) as e:
            print(f"ERRORE: {e}")
            sys.exit(1)
        print(f"OK: pratica {dati['practice_id']} importata")

    else:
        esito = importa_bonifici(conn, leggi_csv(percorso))
        importati, gia, dubbi = esito["importati"], esito["gia_importati"], esito["da_verificare"]
        print(f"Importati ({len(importati)}):      {', '.join(importati) or 'nessuno'}")
        print(f"Gia' importati ({len(gia)}): {', '.join(gia) or 'nessuno'}")
        print(f"Da verificare ({len(dubbi)}):  {'' if dubbi else 'nessuno'}")
        for id_mov, motivo in dubbi:
            print(f"  {id_mov}: {motivo}")


if __name__ == "__main__":
    main()
