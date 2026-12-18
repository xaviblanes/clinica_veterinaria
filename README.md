# Clínica veterinària (Flask + MongoDB)

## Posada en marxa

Baixa el repositori:
```
git clone https://github.com/xaviblanes/clinica_veterinaria.git
cd clinica_veterinaria
```

Introduix aquest codi en la terminal:

```bash
python3 -m venv venv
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

## Explorar MongoDB
```
docker run -d \
  --name mongo-express \
  --link mongo:mongo \
  -p 8081:8081 \
  -e ME_CONFIG_MONGODB_SERVER="mongo" \
  -e ME_CONFIG_BASICAUTH_USERNAME="admin" \
  -e ME_CONFIG_BASICAUTH_PASSWORD="pass" \
  mongo-express
```
Pots vore els canvis en el port 8081 USERNAME="admin" i PASSWORD="pass"
