# main.py


from flask import Flask
import os

app = Flask(__name__)


firebase_keys = {
    "apiKey": "AIzaSyBP3E9bEJjGy0lmUZa6WaQc3qFATq-rRXM",
    "authDomain": "otakupulse-db.firebaseapp.com",
    "projectId": "otakupulse-db",
    "storageBucket": "otakupulse-db.firebasestorage.app",
    "messagingSenderId": "4645620587",
    "appId": "1:4645620587:web:753c80e920286f1adada2e"
}

print("Render backend is awake. Database keys locked in.")

