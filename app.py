
import os
import mysql.connector
import hmac
from functools import wraps
from flask import Flask, request

app = Flask(__name__)
def read_secret(name):
    with open(f".run/secrets/{name}") as f:
        return f.read().strip()

def require_role(*allowed_roles):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get("Authorization", "")

            scheme, _, token = auth_header.partition(" ")

            if scheme.lower() != "bearer" or not token:
                return {"error": "Authentication required"}, 401, {
                    "WWW-Authenticate": "Bearer"
                }

            try:
                viewer_token = read_secret("viewer_token")
                admin_token = read_secret("admin_token")
            except OSError:
                return {"error": "Authentication unavailable"}, 503

            if not viewer_token or not admin_token or viewer_token == admin_token:
                return {"error": "Authentication unavailable"}, 503

            if hmac.compare_digest(token.encode(), admin_token.encode()):
                role = "admin"

            elif hmac.compare_digest(token.encode(), viewer_token.encode()):
                role = "viewer"

            else:
                return {"error": "Invalid token"}, 401, {
                    "WWW-Authenticate": "Bearer"
                }

            if role not in allowed_roles:
                return {"error": "Access forbidden"}, 403

            return func(*args, **kwargs)

        return wrapper
    return decorator

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER"),
        password=open("/run/secrets/db_password").read().strip(),
        database=os.getenv("DB_NAME")
    )


@app.route("/")
def home():
    return "welcome to my devops project - version 1.2."


@app.route("/health")
def health():
    return {"status": "healthy"}


@app.route("/db-test")
def db_test():
    connection = None

    try:
        connection = get_db_connection()
        return {"database": "Connected successfully"}

    except Exception as e:
        return {"database": "Connection failed", "error": str(e)}, 500

    finally:
        if connection:
            connection.close()


@app.route("/students", methods=["POST"])
@require_role("admin")
def add_student():
    data = request.get_json()

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "INSERT INTO students (name, course) VALUES (%s, %s)",
            (data["name"], data["course"])
        )

        connection.commit()

        return {"message": "Student added successfully"}, 201

    except Exception as e:
        if connection:
            connection.rollback()

        return {"error": str(e)}, 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


@app.route("/students", methods=["GET"])
@require_role("viewer", "admin")
def get_students():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT * FROM students")
        students = cursor.fetchall()

        return students

    except Exception as e:
        return {"error": str(e)}, 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


@app.route("/students/<int:student_id>", methods=["PUT"])
@require_role("admin")
def update_student(student_id):
    data = request.get_json()

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "UPDATE students SET course = %s WHERE id = %s",
            (data["course"], student_id)
        )

        if cursor.rowcount == 0:
            return {"error": "Student not found"}, 404

        connection.commit()

        return {"message": "Student updated successfully"}

    except Exception as e:
        if connection:
            connection.rollback()

        return {"error": str(e)}, 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


@app.route("/students/<int:student_id>", methods=["DELETE"])
@require_role("admin")
def delete_student(student_id):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM students WHERE id = %s",
            (student_id,)
        )

        if cursor.rowcount == 0:
            return {"error": "Student not found"}, 404

        connection.commit()

        return {"message": "Student deleted successfully"}

    except Exception as e:
        if connection:
            connection.rollback()

        return {"error": str(e)}, 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

