from flask import Flask, jsonify, request
from flask_cors import CORS
from flasgger import Swagger
from dotenv import load_dotenv
import pymysql
import os

load_dotenv()

app = Flask(__name__)
CORS(app)

swagger = Swagger(app, template={
    "swagger": "2.0",
    "info": {
        "title": "NoteBlock API",
        "description": "API REST para gestionar notas importantes dentro de una organización.",
        "version": "1.0.0"
    },
    "basePath": "/",
    "schemes": ["http"]
})


def get_connection():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "noteblock_db"),
        cursorclass=pymysql.cursors.DictCursor
    )


def format_note(note):
    if not note:
        return None

    return {
        "id": note["id"],
        "title": note["title"],
        "content": note["content"],
        "category": note["category"],
        "status": note["status"],
        "important": bool(note["important"]),
        "created_at": str(note["created_at"])
    }


@app.get("/api/health")
def health():
    """Verificar estado de la API.
    ---
    responses:
      200:
        description: API funcionando correctamente
    """
    return jsonify({
        "ok": True,
        "message": "NoteBlock API funcionando correctamente"
    })


@app.get("/api/notes")
def get_notes():
    """Listar notas.
    ---
    parameters:
      - name: q
        in: query
        type: string
        required: false
        description: Buscar por título, contenido o categoría
    responses:
      200:
        description: Lista de notas
    """
    query = request.args.get("q", "").strip()

    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            if query:
                sql = """
                    SELECT id, title, content, category, status, important, created_at
                    FROM notes
                    WHERE title LIKE %s
                       OR content LIKE %s
                       OR category LIKE %s
                    ORDER BY created_at DESC
                """
                search = f"%{query}%"
                cursor.execute(sql, (search, search, search))
            else:
                sql = """
                    SELECT id, title, content, category, status, important, created_at
                    FROM notes
                    ORDER BY created_at DESC
                """
                cursor.execute(sql)

            notes = cursor.fetchall()

        return jsonify([format_note(note) for note in notes]), 200

    except Exception as error:
        return jsonify({
            "ok": False,
            "error": str(error)
        }), 500

    finally:
        connection.close()


@app.get("/api/notes/<int:note_id>")
def get_note_by_id(note_id):
    """Obtener una nota por ID.
    ---
    parameters:
      - name: note_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: Nota encontrada
      404:
        description: Nota no encontrada
    """
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            sql = """
                SELECT id, title, content, category, status, important, created_at
                FROM notes
                WHERE id = %s
            """
            cursor.execute(sql, (note_id,))
            note = cursor.fetchone()

        if not note:
            return jsonify({
                "ok": False,
                "message": "Nota no encontrada"
            }), 404

        return jsonify(format_note(note)), 200

    except Exception as error:
        return jsonify({
            "ok": False,
            "error": str(error)
        }), 500

    finally:
        connection.close()


@app.post("/api/notes")
def create_note():
    """Crear una nota.
    ---
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - title
            - content
          properties:
            title:
              type: string
            content:
              type: string
            category:
              type: string
            status:
              type: string
            important:
              type: boolean
    responses:
      201:
        description: Nota creada correctamente
    """
    data = request.get_json() or {}

    title = data.get("title", "").strip()
    content = data.get("content", "").strip()
    category = data.get("category", "General").strip()
    status = data.get("status", "Pendiente").strip()
    important = bool(data.get("important", False))

    if not title or not content:
        return jsonify({
            "ok": False,
            "message": "El título y el contenido son obligatorios"
        }), 400

    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            sql = """
                INSERT INTO notes (title, content, category, status, important)
                VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (title, content, category, status, important))
            connection.commit()

            note_id = cursor.lastrowid

            cursor.execute("""
                SELECT id, title, content, category, status, important, created_at
                FROM notes
                WHERE id = %s
            """, (note_id,))

            note = cursor.fetchone()

        return jsonify(format_note(note)), 201

    except Exception as error:
        connection.rollback()

        return jsonify({
            "ok": False,
            "error": str(error)
        }), 500

    finally:
        connection.close()


@app.put("/api/notes/<int:note_id>")
def update_note(note_id):
    """Actualizar una nota.
    ---
    parameters:
      - name: note_id
        in: path
        type: integer
        required: true
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            title:
              type: string
            content:
              type: string
            category:
              type: string
            status:
              type: string
            important:
              type: boolean
    responses:
      200:
        description: Nota actualizada correctamente
      404:
        description: Nota no encontrada
    """
    data = request.get_json() or {}

    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM notes WHERE id = %s", (note_id,))
            exists = cursor.fetchone()

            if not exists:
                return jsonify({
                    "ok": False,
                    "message": "Nota no encontrada"
                }), 404

            sql = """
                UPDATE notes
                SET title = %s,
                    content = %s,
                    category = %s,
                    status = %s,
                    important = %s
                WHERE id = %s
            """

            cursor.execute(sql, (
                data.get("title", ""),
                data.get("content", ""),
                data.get("category", "General"),
                data.get("status", "Pendiente"),
                bool(data.get("important", False)),
                note_id
            ))

            connection.commit()

            cursor.execute("""
                SELECT id, title, content, category, status, important, created_at
                FROM notes
                WHERE id = %s
            """, (note_id,))

            note = cursor.fetchone()

        return jsonify(format_note(note)), 200

    except Exception as error:
        connection.rollback()

        return jsonify({
            "ok": False,
            "error": str(error)
        }), 500

    finally:
        connection.close()


@app.delete("/api/notes/<int:note_id>")
def delete_note(note_id):
    """Eliminar una nota.
    ---
    parameters:
      - name: note_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: Nota eliminada correctamente
      404:
        description: Nota no encontrada
    """
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM notes WHERE id = %s", (note_id,))
            exists = cursor.fetchone()

            if not exists:
                return jsonify({
                    "ok": False,
                    "message": "Nota no encontrada"
                }), 404

            cursor.execute("DELETE FROM notes WHERE id = %s", (note_id,))
            connection.commit()

        return jsonify({
            "ok": True,
            "message": "Nota eliminada correctamente"
        }), 200

    except Exception as error:
        connection.rollback()

        return jsonify({
            "ok": False,
            "error": str(error)
        }), 500

    finally:
        connection.close()


if __name__ == "__main__":
    app.run(debug=True, port=5000)