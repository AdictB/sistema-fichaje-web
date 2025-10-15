from flask import Flask, render_template, request, jsonify, send_from_directory
import sqlite3
import os
from datetime import datetime

app = Flask(__name__)
DB_FILE = "registros.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS registros (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_hora TEXT NOT NULL,
            nombre TEXT NOT NULL,
            tipo TEXT NOT NULL,
            grupo TEXT NOT NULL,
            camara TEXT NOT NULL,
            foto TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    conn = get_db_connection()
    # Obtener filtros
    nombre = request.args.get('nombre', '')
    grupo = request.args.get('grupo', '')
    fecha_inicio = request.args.get('fecha_inicio', '')
    fecha_fin = request.args.get('fecha_fin', '')

    query = "SELECT * FROM registros WHERE 1=1"
    params = []

    if nombre:
        query += " AND nombre LIKE ?"
        params.append(f"%{nombre}%")
    if grupo:
        query += " AND grupo = ?"
        params.append(grupo)
    if fecha_inicio:
        query += " AND fecha_hora >= ?"
        params.append(fecha_inicio + " 00:00:00")
    if fecha_fin:
        query += " AND fecha_hora <= ?"
        params.append(fecha_fin + " 23:59:59")

    query += " ORDER BY fecha_hora DESC LIMIT 1000"

    rows = conn.execute(query, params).fetchall()
    conn.close()

    return render_template('index.html', registros=rows)

@app.route('/api/guardar_registro', methods=['POST'])
def api_guardar_registro():
    data = request.json
    fecha_hora = data.get('fecha_hora')
    nombre = data.get('nombre')
    tipo = data.get('tipo')
    grupo = data.get('grupo')
    camara = data.get('camara')
    foto = data.get('foto')

    if not all([fecha_hora, nombre, tipo, grupo, camara, foto]):
        return jsonify({"error": "Faltan datos"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO registros (fecha_hora, nombre, tipo, grupo, camara, foto)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (fecha_hora, nombre, tipo, grupo, camara, foto))
    conn.commit()
    conn.close()

    return jsonify({"status": "ok"}), 200

@app.route('/consultas')
def consultas():
    nombre = request.args.get('nombre', '')
    fecha = request.args.get('fecha', '')
    conn = get_db_connection()

    if nombre and fecha:
        # Consulta: tiempo entre entrada y salida en un día
        cursor = conn.execute('''
            SELECT tipo, fecha_hora FROM registros
            WHERE nombre = ? AND fecha_hora LIKE ?
            ORDER BY fecha_hora
        ''', (nombre, f"{fecha}%"))
        registros = cursor.fetchall()

        entrada = None
        tiempo_trabajado = 0
        for tipo, hora in registros:
            if tipo == "ENTRADA" and not entrada:
                entrada = datetime.strptime(hora, "%Y-%m-%d %H:%M:%S")
            elif tipo == "SALIDA" and entrada:
                salida = datetime.strptime(hora, "%Y-%m-%d %H:%M:%S")
                diferencia = (salida - entrada).total_seconds() / 60
                tiempo_trabajado += diferencia
                entrada = None

        conn.close()
        return jsonify({"tiempo_trabajado_minutos": round(tiempo_trabajado, 2)})

    # Consulta: días sin fichar
    elif nombre:
        cursor = conn.execute('''
            SELECT DISTINCT substr(fecha_hora, 1, 10) as dia FROM registros
            WHERE nombre = ?
            ORDER BY dia DESC
        ''', (nombre,))
        fechas = [row['dia'] for row in cursor.fetchall()]
        conn.close()
        return jsonify({"dias_fichados": fechas})

    conn.close()
    return jsonify({"error": "Faltan parámetros"})

@app.route('/static/fichajes/<grupo>/<tipo>/<filename>')
def fichaje_img(grupo, tipo, filename):
    # Sirve imágenes desde la carpeta fichajes
    return send_from_directory(os.path.join('..', 'fichajes', grupo, tipo), filename)

if __name__ == '__main__':
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)