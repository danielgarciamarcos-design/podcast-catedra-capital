import os, json, asyncio, smtplib, datetime
from email.message import EmailMessage
from google import genai
from google.genai import types
import edge_tts
from pydub import AudioSegment

hoy = datetime.date.today().strftime("%Y-%m-%d")

HISTORIAL_PATH = "historial_temas.json"
if not os.path.exists(HISTORIAL_PATH):
    with open(HISTORIAL_PATH, "w", encoding="utf-8") as f:
        json.dump([], f)
with open(HISTORIAL_PATH, "r", encoding="utf-8") as f:
    historial = json.load(f)

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
prompt = f"""Eres Productor Ejecutivo y Guionista Senior del pódcast diario 'Oposita al Día' de Cátedra Capital, dirigido a opositores de Administrativo (C1) y Auxiliar Administrativo (C2) en España y Castilla y León. Hoy es {hoy}.
Temas ya tratados anteriormente (PROHIBIDO REPETIR): {json.dumps(historial[-20:], ensure_ascii=False)}

Redacta un guion conversacional ágil, cercano y cero pedante (aprox. 650 palabras, 4 a 5 minutos) entre:
- PABLO (presentador español de 35 años, directo y estratégico)
- ANA (presentadora española de 35 años, práctica, cercana y motivadora)

REGLAS OBLIGATORIAS:
1. Escribe todos los números, leyes y direcciones en palabras para que se pronuncien bien en voz alta (ej. 'tres mil setecientas cincuenta', 'Ley treinta y nueve barra dos mil quince', 'uve doble, uve doble, uve doble, punto cátedra capital punto es').
2. Abre SIEMPRE con esta cuña corta:
[PABLO]: Muy buenas, opositores. Arrancamos Oposita al Día, el pódcast de Cátedra Capital, el centro de formación que tenemos en León y una auténtica suerte para preparar tu plaza aquí mismo.
[ANA]: Con clases presenciales en Plaza de Santo Domingo y online en directo. ¡Vamos al lío con lo de hoy!
3. Bloque 1: Actualidad, estrategia de convocatoria o claves de temario de oposiciones C1 y C2 (Estado, Castilla y León, León).
4. Bloque 2: Una píldora práctica inédita de técnica de estudio, memoria o estrategia de examen tipo test.
5. Cierra SIEMPRE con esta cuña corta:
[ANA]: Si quieres preparar tu plaza en serio, tienes una oportunidad de lujo aquí en León con Cátedra Capital, en la Plaza de Santo Domingo, cuatro, octavo, o desde casa con nuestras clases online en directo.
[PABLO]: Llama o escribe a Patri al seis cero seis, diecinueve, quince, cuarenta y ocho, o a Dani al seis dieciséis, setenta y siete, noventa y ocho, ochenta y dos, o entra en uve doble, uve doble, uve doble, punto cátedra capital punto es. ¡Hasta mañana!

Devuelve ÚNICAMENTE un JSON válido: {{"titulo": "Título breve", "tema_resumen": "Resumen 1 frase", "dialogos": [{{"voz": "PABLO", "texto": "..."}}, {{"voz": "ANA", "texto": "..."}}]}}"""

resp = client.models.generate_content(
    model="gemini-3.8-flash",
    contents=prompt,
    config=types.GenerateContentConfig(response_mime_type="application/json")
)
guion = json.loads(resp.text)

async def producir():
    pista = AudioSegment.silent(duration=2500)
    for i, linea in enumerate(guion["dialogos"]):
        voz = "es-ES-AlvaroNeural" if linea["voz"].upper() == "PABLO" else "es-ES-XimenaNeural"
        fn = f"v_{i}.mp3"
        await edge_tts.Communicate(linea["texto"], voz, rate="+2%", pitch="-2Hz").save(fn)
        pista += AudioSegment.from_mp3(fn) + AudioSegment.silent(duration=320)
        os.remove(fn)

    intro = AudioSegment.from_mp3("sintonia_entrada.mp3")[:6000].fade_out(2200)
    outro = AudioSegment.from_mp3("sintonia_final.mp3")[:7000].fade_in(1500).fade_out(2000)
    fondo = AudioSegment.from_mp3("musica_fondo.mp3") - 20
    while len(fondo) < len(pista):
        fondo += fondo
    final = fondo[:len(pista)].overlay(pista).overlay(intro, position=0) + outro

    ruta = f"Catedra_Podcast_{hoy}.mp3"
    final.export(ruta, format="mp3", bitrate="192k")

    historial.append(f"{hoy}: {guion['tema_resumen']}")
    with open(HISTORIAL_PATH, "w", encoding="utf-8") as f:
        json.dump(historial, f, ensure_ascii=False, indent=2)

    msg = EmailMessage()
    msg["Subject"] = f"🎙️ Oposita al Día ({hoy}): {guion['titulo']}"
    msg["From"] = msg["To"] = os.environ["GMAIL_USER"]
    msg.set_content(f"Episodio de hoy de 'Oposita al Día' con Pablo y Ana ({len(final)/60000:.2f} min).")
    msg.add_attachment(open(ruta, "rb").read(), maintype="audio", subtype="mpeg", filename=ruta)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(os.environ["GMAIL_USER"], os.environ["GMAIL_APP_PASSWORD"])
        s.send_message(msg)

    print(f"✅ ¡EPISODIO GENERADO Y ENVIADO! ({len(final)/60000:.2f} min): {guion['titulo']}")

asyncio.run(producir())
