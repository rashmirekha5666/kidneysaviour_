from flask import Flask, request, jsonify
from flask_cors import CORS
import joblib
import numpy as np
import os
import traceback
from groq import Groq
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)

# Groq Configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
client = None
if GROQ_API_KEY:
    try:
        client = Groq(api_key=GROQ_API_KEY)
    except Exception as e:
        print(f"Error initializing Groq: {e}")

# Load model, scaler and feature names
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

model = None
scaler = None
features = None
load_error = None

try:
    # Look for files in the same directory as app.py
    model_path = os.path.join(CURRENT_DIR, 'kidney_model.pkl')
    scaler_path = os.path.join(CURRENT_DIR, 'scaler.pkl')
    features_path = os.path.join(CURRENT_DIR, 'features_list.pkl')
    
    if os.path.exists(model_path):
        model = joblib.load(model_path)
        scaler = joblib.load(scaler_path)
        features = joblib.load(features_path)
    else:
        load_error = f"Model files not found"
except Exception as e:
    load_error = str(e)
    print(f"Error loading model: {e}")

@app.route('/predict', methods=['POST'])
def predict():
    if model is None:
        return jsonify({'error': f'Model not loaded: {load_error}'}), 500
    try:
        data = request.json
        input_data = []
        for feat in features:
            val = data.get(feat, 0)
            input_data.append(float(val))
        
        input_scaled = scaler.transform([input_data])
        prediction = model.predict(input_scaled)[0]
        probability = model.predict_proba(input_scaled)[0][1]
        
        result = {
            'classification': 'ckd' if prediction == 1 else 'notckd',
            'confidence': float(probability),
            'risk_level': 'High' if probability > 0.7 else 'Moderate' if probability > 0.3 else 'Low'
        }
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/chat', methods=['POST'])
def chat():
    if client is None:
        return jsonify({'error': 'AI client not initialized. Check GROQ_API_KEY.'}), 500
    try:
        user_message = request.json.get('message')
        system_prompt = """You are KidneyGuard AI, a professional medical assistant specializing in early detection of kidney disease. 
        Your knowledge is based on a clinical dataset of 400 patients. 
        Key markers: Albumin, Serum Creatinine, Hemoglobin, Specific Gravity.
        Always be professional, empathetic, and clear that you provide assessments, not final clinical diagnoses."""

        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            temperature=0.7,
            max_tokens=1024,
        )
        return jsonify({'reply': completion.choices[0].message.content})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

if __name__ == '__main__':
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
