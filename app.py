
import os
import mysql.connector
from flask import Flask, request

app = Flask(__name__)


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

