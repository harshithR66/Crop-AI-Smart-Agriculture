
from pydantic import BaseModel, Field
from fastapi import FastAPI, HTTPException
import joblib
import pandas as pd
from pathlib import Path

from database import get_db_connection

app = FastAPI(
    title="Crop Suitability Prediction API",
    description="Random Forest based Crop Recommendation System",
    version="1.1"
)

# Load ML model
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "crop_model.pkl"

model = joblib.load(MODEL_PATH)

print("Random Forest model loaded successfully!")


# Input parameters
class CropInput(BaseModel):
    N: float = Field(ge=0)
    P: float = Field(ge=0)
    K: float = Field(ge=0)
    temperature: float
    humidity: float = Field(ge=0, le=100)
    ph: float = Field(ge=0, le=14)
    rainfall: float = Field(ge=0)


# Home endpoint
@app.get("/")
def home():
    return {
        "message": "Crop Suitability Prediction API is running",
        "algorithm": "Random Forest"
    }


# Health endpoint
@app.get("/health")
def health():
    return {
        "status": "Healthy",
        "model_loaded": model is not None
    }


# Crop prediction endpoint
@app.post("/predict")
def predict_crop(data: CropInput):

    connection = None
    cursor = None

    try:
        input_data = pd.DataFrame([{
            "N": data.N,
            "P": data.P,
            "K": data.K,
            "temperature": data.temperature,
            "humidity": data.humidity,
            "ph": data.ph,
            "rainfall": data.rainfall
        }])

        # Generate prediction
        prediction = model.predict(input_data)[0]

        # Calculate confidence
        probabilities = model.predict_proba(input_data)[0]
        confidence = round(float(max(probabilities)) * 100, 2)

        # Save prediction in MySQL
        connection = get_db_connection()

        if connection is None:
            raise HTTPException(
                status_code=503,
                detail="Unable to connect to MySQL database"
            )

        cursor = connection.cursor()

        query = """
            INSERT INTO prediction_history
            (nitrogen, phosphorus, potassium, temperature,
             humidity, ph, rainfall, recommended_crop, confidence_score)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        values = (
            data.N,
            data.P,
            data.K,
            data.temperature,
            data.humidity,
            data.ph,
            data.rainfall,
            str(prediction),
            confidence
        )

        cursor.execute(query, values)
        connection.commit()

        return {
            "recommended_crop": str(prediction),
            "confidence_score": confidence,
            "algorithm": "Random Forest",
            "database_status": "Prediction saved successfully"
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()
