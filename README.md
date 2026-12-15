# Clínica veterinària (Flask + MongoDB)

## Posada en marxa
```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # ajusta MONGO_URI si cal
python app.py
```
Obri http://127.0.0.1:5000

Necessites MongoDB en marxa (local o Atlas). Amb Docker:
`docker run -d -p 27017:27017 --name mongo mongo:7`

## Col·leccions
- `pets`: name, species, breed, birth_date, owner_name, owner_phone, owner_email, created_at
- `appointments`: pet_id, slot (datetime), reason, created_at — índex únic sobre `slot`
